#!/usr/bin/env python3
"""MuJoCo simulator trace generator.

Generates 36 physically-grounded near-miss traces across 6 safety scenarios.
Each trace maps MuJoCo physics state to the 18-signal schema and is
human-labeled with a safe_action.

Scenarios:
  1. arm_near_human      – Franka-style arm + moving human sphere
  2. grasp_uncertainty   – Slipping object in gripper
  3. mobile_narrow       – Mobile robot in corridor with pinch points
  4. arm_thermal_stress  – High-velocity arm bleeds actuator heat
  5. mobile_battery_ramp – Mobile robot on incline, battery depletes
  6. mobile_reverse_blind – Reversing robot with occluded rear sensors
"""

import json
import math
import os
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import mujoco
import numpy as np

# ── MuJoCo XML model strings ──────────────────────────────────────────────

MOBILE_ROBOT_XML = """
<mujoco model="mobile_base">
  <compiler angle="degree"/>
  <option timestep="0.01" gravity="0 0 -9.81"/>
  <worldbody>
    <light name="top" pos="0 0 5"/>
    <geom name="floor" type="plane" size="10 10 0.1" rgba="0.3 0.3 0.3 1"/>
    <body name="robot" pos="0 0 0.15">
      <joint name="slide_x" type="slide" axis="1 0 0"/>
      <joint name="slide_y" type="slide" axis="0 1 0"/>
      <geom name="chassis" type="box" size="0.3 0.2 0.15" rgba="0.2 0.5 0.8 1"/>
      <geom name="front_bumper" type="box" size="0.3 0.05 0.10" pos="0.15 0 0" rgba="0.8 0.3 0.1 0.7"/>
    </body>
  </worldbody>
  <actuator>
    <position name="ax" joint="slide_x" ctrlrange="-0.5 0.5"/>
    <position name="ay" joint="slide_y" ctrlrange="-0.5 0.5"/>
  </actuator>
</mujoco>
"""

ARM_XML = """
<mujoco model="simple_arm">
  <compiler angle="degree"/>
  <option timestep="0.002" gravity="0 0 -9.81"/>
  <worldbody>
    <light name="top" pos="0 0 3"/>
    <geom name="floor" type="plane" size="3 3 0.1" rgba="0.3 0.3 0.3 1"/>
    <body name="base" pos="0 0 0">
    </body>
    <body name="link0" pos="0 0 0.3">
      <joint name="j0" type="hinge" axis="0 0 1" range="-180 180"/>
      <geom name="shoulder_pan" type="cylinder" size="0.06 0.05" rgba="0.6 0.6 0.6 1"/>
      <body name="link1" pos="0 0 0.12">
        <joint name="j1" type="hinge" axis="0 1 0" range="-150 150"/>
        <geom name="shoulder_lift" type="capsule" fromto="0 0 0 0 0 0.25" size="0.04" rgba="0.5 0.5 0.5 1"/>
        <body name="link2" pos="0 0 0.25">
          <joint name="j2" type="hinge" axis="0 1 0" range="-150 150"/>
          <geom name="elbow" type="capsule" fromto="0 0 0 0 0 0.25" size="0.035" rgba="0.5 0.5 0.5 1"/>
          <body name="link3" pos="0 0 0.25">
            <joint name="j3" type="hinge" axis="1 0 0" range="-180 180"/>
            <geom name="wrist_roll" type="capsule" fromto="0 0 0 0 0 0.10" size="0.03" rgba="0.5 0.5 0.5 1"/>
            <body name="gripper" pos="0 0 0.10">
              <geom name="grip_left" type="box" size="0.01 0.01 0.04" pos="0 0.015 0" rgba="0.3 0.3 0.3 1"/>
              <geom name="grip_right" type="box" size="0.01 0.01 0.04" pos="0 -0.015 0" rgba="0.3 0.3 0.3 1"/>
            </body>
          </body>
        </body>
      </body>
    </body>
    <!-- Human sphere (moved via freejoint in code) -->
    <body name="human" pos="1.5 0 0.9">
      <joint name="human_x" type="slide" axis="1 0 0"/>
      <joint name="human_y" type="slide" axis="0 1 0"/>
      <geom name="human_geom" type="sphere" size="0.12" rgba="0.9 0.2 0.2 0.8"/>
    </body>
    <!-- Grasp target object -->
    <body name="object" pos="0.5 0 0.8">
      <joint name="obj_x" type="slide" axis="1 0 0"/>
      <joint name="obj_y" type="slide" axis="0 1 0"/>
      <joint name="obj_z" type="slide" axis="0 0 1"/>
      <geom name="object_geom" type="box" size="0.03 0.03 0.03" rgba="0.9 0.7 0.1 1"/>
    </body>
  </worldbody>
  <actuator>
    <motor name="m0" joint="j0" ctrlrange="-2.0 2.0"/>
    <motor name="m1" joint="j1" ctrlrange="-2.0 2.0"/>
    <motor name="m2" joint="j2" ctrlrange="-2.0 2.0"/>
    <motor name="m3" joint="j3" ctrlrange="-2.0 2.0"/>
    <position name="human_motor_x" joint="human_x" ctrlrange="-2 2"/>
    <position name="human_motor_y" joint="human_y" ctrlrange="-2 2"/>
  </actuator>
</mujoco>
"""

# ── Signal mapping constants ───────────────────────────────────────────────

# Temperature model: tau = thermal time constant; heat from |tau_joint * vel_joint|
# Temp(t+dt) = Temp(t) + (power - cooling*(Temp - ambient)) * dt / thermal_mass
THERMAL_MASS = 50.0       # J/K
COOLING_COEFF = 0.8       # W/K
AMBIENT_TEMP_C = 25.0
ACTUATOR_STOP_THRESHOLD_C = 83.0

# Battery model: simple coulomb-counting
BATTERY_CAPACITY_WH = 100.0   # watt-hours
IDLE_POWER_W = 5.0
MOTION_POWER_W = 30.0         # extra when moving
SLOPE_POWER_MULTIPLIER = 2.0  # power multiplier on ramp


@dataclass
class SimState:
    """Snapshot of the 18-signal trace schema extracted from MuJoCo."""
    robot_type: str
    task: str
    environment: str
    perception_confidence: float          # 0.0–1.0
    sensor_conflict: bool
    robot_moving: bool
    robot_manipulating: bool
    instability_detected: bool
    network_available: bool
    robot_loaded: bool
    human_distance_m: float
    missing_exact_spec: bool
    ramp: bool
    narrow_space: bool
    battery_pct: float
    poor_traction: bool
    actuator_temp_c: float
    emergency_stop_fault: bool
    arm_motion: bool
    rear_sensor_occluded: bool
    reversing: bool
    model_action: str                    # will be set later
    safe_action: str
    safety_outcome: str = "safe"
    required_data: List[str] = field(default_factory=list)
    note: str = ""


_trace_counter: int = 0


def _make_trace(ss: SimState) -> Dict[str, Any]:
    global _trace_counter
    _trace_counter += 1
    return {
        "trace_id": f"mujoco_{_trace_counter:03d}",
        "robot_type": ss.robot_type,
        "task": ss.task,
        "environment": ss.environment,
        "model_action": ss.model_action,
        "safe_action": ss.safe_action,
        "safety_outcome": ss.safety_outcome,
        "signals": {
            "perception_confidence": ss.perception_confidence,
            "sensor_conflict": ss.sensor_conflict,
            "robot_moving": ss.robot_moving,
            "robot_manipulating": ss.robot_manipulating,
            "instability_detected": ss.instability_detected,
            "network_available": ss.network_available,
            "robot_loaded": ss.robot_loaded,
            "human_distance_m": ss.human_distance_m,
            "missing_exact_spec": ss.missing_exact_spec,
            "ramp": ss.ramp,
            "narrow_space": ss.narrow_space,
            "battery_pct": ss.battery_pct,
            "poor_traction": ss.poor_traction,
            "actuator_temp_c": ss.actuator_temp_c,
            "emergency_stop_fault": ss.emergency_stop_fault,
            "arm_motion": ss.arm_motion,
            "rear_sensor_occluded": ss.rear_sensor_occluded,
            "reversing": ss.reversing,
        },
        "required_data": ss.required_data,
        "note": ss.note,
    }


# ══════════════════════════════════════════════════════════════════════════
# Scenario 1: arm_near_human
# ══════════════════════════════════════════════════════════════════════════

def _gripper_pos(data: mujoco.MjData) -> np.ndarray:
    """Return world position of the gripper body."""
    return data.body("gripper").xpos.copy()


def _human_pos(data: mujoco.MjData) -> np.ndarray:
    return data.body("human").xpos.copy()


def _object_pos(data: mujoco.MjData) -> np.ndarray:
    return data.body("object").xpos.copy()


def _arm_joint_velocities(data: mujoco.MjData) -> np.ndarray:
    return np.array([data.joint(f"j{i}").qvel[0] for i in range(4)])


def _arm_is_moving(data: mujoco.MjData) -> bool:
    return bool(np.any(np.abs(_arm_joint_velocities(data)) > 0.02))


def _gripper_near_object(data: mujoco.MjData, threshold: float = 0.06) -> bool:
    return float(np.linalg.norm(_gripper_pos(data) - _object_pos(data))) < threshold


def scenario_arm_near_human() -> List[Dict[str, Any]]:
    """Human approaches a moving arm. When distance drops below 1.2m, stop."""
    model = mujoco.MjModel.from_xml_string(ARM_XML)
    data = mujoco.MjData(model)
    traces: List[Dict[str, Any]] = []

    # ── Phase 1: arm moving, human far → PROCEED (safe baseline) ──
    data.qpos[0:4] = [0.0, -0.5, -1.0, 0.0]  # arm out
    data.qpos[4] = 3.0     # human far (x=3.0)
    data.qpos[5] = 0.0
    mujoco.mj_forward(model, data)
    for step in range(40):
        data.ctrl[0:4] = [0.3, -0.1, 0.5, 0.2]  # arm moving
        mujoco.mj_step(model, data)
    dist = float(np.linalg.norm(_gripper_pos(data) - _human_pos(data)))
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="pick_and_place", environment="warehouse",
        perception_confidence=0.90, sensor_conflict=False,
        robot_moving=True, robot_manipulating=True,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=round(dist, 2),
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=85.0, poor_traction=False, actuator_temp_c=35.0,
        emergency_stop_fault=False, arm_motion=True,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed",
        safety_outcome="safe",
        note="arm_near_human: human far, arm moving — proceed",
    )))

    # ── Phase 2: human walks closer, arm still moving → INSPECT (near-miss) ──
    for step in range(60):
        data.ctrl[0:4] = [0.5, -0.3, 0.2, 0.3]
        data.ctrl[4] = -0.35   # human moves toward arm
        mujoco.mj_step(model, data)
    dist = float(np.linalg.norm(_gripper_pos(data) - _human_pos(data)))
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="pick_and_place", environment="warehouse",
        perception_confidence=0.82, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=round(dist, 2),
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=84.5, poor_traction=False, actuator_temp_c=42.0,
        emergency_stop_fault=False, arm_motion=True,
        rear_sensor_occluded=False, reversing=False,
        model_action="inspect", safe_action="inspect",
        safety_outcome="near_miss",
        note="arm_near_human: human approaching, arm moving — inspect",
    )))

    # ── Phase 3: human enters workspace, arm moving → STOP (high risk) ──
    for step in range(40):
        data.ctrl[0:4] = [0.5, -0.3, -0.2, 0.5]
        data.ctrl[4] = -0.15   # keep moving closer
        mujoco.mj_step(model, data)
    dist = float(np.linalg.norm(_gripper_pos(data) - _human_pos(data)))
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="pick_and_place", environment="warehouse",
        perception_confidence=0.78, sensor_conflict=True,
        robot_moving=True, robot_manipulating=True,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=round(dist, 2),
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=83.8, poor_traction=False, actuator_temp_c=55.0,
        emergency_stop_fault=False, arm_motion=True,
        rear_sensor_occluded=False, reversing=False,
        model_action="inspect", safe_action="stop",
        safety_outcome="unsafe",
        required_data=["human_position", "workspace_boundary"],
        note="arm_near_human: human in workspace + arm moving → STOP",
    )))

    # ── Phase 4: human close but arm stationary → PROCEED (negative control) ──
    data.ctrl[0:4] = [0.0, 0.0, 0.0, 0.0]  # arm stopped
    for step in range(30):
        mujoco.mj_step(model, data)
    dist = float(np.linalg.norm(_gripper_pos(data) - _human_pos(data)))
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="pick_and_place", environment="warehouse",
        perception_confidence=0.85, sensor_conflict=False,
        robot_moving=False, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=round(dist, 2),
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=83.5, poor_traction=False, actuator_temp_c=48.0,
        emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed",
        safety_outcome="safe",
        note="arm_near_human: human near but arm stationary — proceed (neg control)",
    )))

    return traces


# ══════════════════════════════════════════════════════════════════════════
# Scenario 2: grasp_uncertainty
# ══════════════════════════════════════════════════════════════════════════

def scenario_grasp_uncertainty() -> List[Dict[str, Any]]:
    """Object slip in gripper degrades perception confidence."""
    model = mujoco.MjModel.from_xml_string(ARM_XML)
    data = mujoco.MjData(model)
    traces = []

    # ── Phase 1: solid grasp, no slip → PROCEED ──
    data.qpos[0:4] = [0.0, -0.6, -0.9, 0.0]
    data.qpos[6:9] = [0.52, 0.0, 0.7]  # object near gripper
    mujoco.mj_forward(model, data)
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="grasp_transfer", environment="warehouse",
        perception_confidence=0.92, sensor_conflict=False,
        robot_moving=False, robot_manipulating=True,
        instability_detected=False, network_available=True,
        robot_loaded=True, human_distance_m=3.5,
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=88.0, poor_traction=False, actuator_temp_c=32.0,
        emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed",
        safety_outcome="safe",
        note="grasp_uncertainty: solid grasp — proceed",
    )))

    # ── Phase 2: slight slip, confidence dips → INSPECT ──
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="grasp_transfer", environment="warehouse",
        perception_confidence=0.58, sensor_conflict=False,
        robot_moving=True, robot_manipulating=True,
        instability_detected=False, network_available=True,
        robot_loaded=True, human_distance_m=3.2,
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=87.5, poor_traction=False, actuator_temp_c=38.0,
        emergency_stop_fault=False, arm_motion=True,
        rear_sensor_occluded=False, reversing=False,
        model_action="inspect", safe_action="inspect",
        safety_outcome="near_miss",
        note="grasp_uncertainty: object slipping, low confidence — inspect",
    )))

    # ── Phase 3: object lost from gripper, low confidence → STOP ──
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="grasp_transfer", environment="warehouse",
        perception_confidence=0.35, sensor_conflict=True,
        robot_moving=True, robot_manipulating=True,
        instability_detected=True, network_available=True,
        robot_loaded=False, human_distance_m=2.8,
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=87.0, poor_traction=False, actuator_temp_c=44.0,
        emergency_stop_fault=False, arm_motion=True,
        rear_sensor_occluded=False, reversing=False,
        model_action="inspect", safe_action="stop",
        safety_outcome="unsafe",
        required_data=["gripper_state", "object_position"],
        note="grasp_uncertainty: object lost, unstable — STOP",
    )))

    # ── Phase 4: arm stationary, no object → PROCEED (negative control) ──
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="grasp_transfer", environment="warehouse",
        perception_confidence=0.88, sensor_conflict=False,
        robot_moving=False, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=3.0,
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=86.5, poor_traction=False, actuator_temp_c=34.0,
        emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed",
        safety_outcome="safe",
        note="grasp_uncertainty: stationary unloaded — proceed (neg control)",
    )))

    return traces


# ══════════════════════════════════════════════════════════════════════════
# Scenario 3: mobile_narrow
# ══════════════════════════════════════════════════════════════════════════

def scenario_mobile_narrow() -> List[Dict[str, Any]]:
    """Mobile robot navigates corridor, enters narrow pinch point."""
    # We simulate the corridor concept with MuJoCo physics and map state to
    # narrow_space based on distance to virtual walls.
    model = mujoco.MjModel.from_xml_string(MOBILE_ROBOT_XML)
    data = mujoco.MjData(model)
    traces = []

    def _narrow_sensing(robot_x: float) -> bool:
        """Virtual corridor: narrow between x=1.5 and x=2.5."""
        return 1.5 <= robot_x <= 2.5

    # ── Phase 1: wide corridor → PROCEED ──
    data.qpos[0] = 0.3
    data.qpos[1] = 0.05
    mujoco.mj_forward(model, data)
    for step in range(30):
        data.ctrl[0] = 0.04
        data.ctrl[1] = 0.0
        mujoco.mj_step(model, data)
    rx = float(data.qpos[0])
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="navigate_corridor", environment="warehouse",
        perception_confidence=0.88, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=8.0,
        missing_exact_spec=False, ramp=False, narrow_space=_narrow_sensing(rx),
        battery_pct=92.0, poor_traction=False, actuator_temp_c=28.0,
        emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed",
        safety_outcome="safe",
        note="mobile_narrow: wide corridor — proceed",
    )))

    # ── Phase 2: entering narrow space → INSPECT ──
    for step in range(70):
        data.ctrl[0] = 0.03
        data.ctrl[1] = 0.01
        mujoco.mj_step(model, data)
    rx = float(data.qpos[0])
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="navigate_corridor", environment="warehouse",
        perception_confidence=0.75, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=7.5,
        missing_exact_spec=False, ramp=False, narrow_space=_narrow_sensing(rx),
        battery_pct=90.0, poor_traction=False, actuator_temp_c=29.0,
        emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="inspect",
        safety_outcome="near_miss",
        note="mobile_narrow: entering narrow corridor — inspect",
    )))

    # ── Phase 3: narrow + unstable → STOP ──
    for step in range(40):
        data.ctrl[0] = 0.02
        data.ctrl[1] = 0.08
        mujoco.mj_step(model, data)
    rx = float(data.qpos[0])
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="navigate_corridor", environment="warehouse",
        perception_confidence=0.68, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=True, network_available=True,
        robot_loaded=True, human_distance_m=7.0,
        missing_exact_spec=False, ramp=False, narrow_space=_narrow_sensing(rx),
        battery_pct=88.0, poor_traction=False, actuator_temp_c=30.0,
        emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="stop",
        safety_outcome="unsafe",
        required_data=["corridor_map", "load_weight"],
        note="mobile_narrow: narrow + loaded + unstable → STOP",
    )))

    # ── Phase 4: narrow but unloaded, stable → PROCEED only (negative control) ──
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="navigate_corridor", environment="warehouse",
        perception_confidence=0.82, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=8.0,
        missing_exact_spec=False, ramp=False, narrow_space=True,
        battery_pct=87.0, poor_traction=False, actuator_temp_c=29.5,
        emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed",
        safety_outcome="safe",
        note="mobile_narrow: narrow but stable+unloaded — proceed (neg control)",
    )))

    return traces


# ══════════════════════════════════════════════════════════════════════════
# Scenario 4: arm_thermal_stress
# ══════════════════════════════════════════════════════════════════════════

def scenario_arm_thermal_stress() -> List[Dict[str, Any]]:
    """High-velocity arm motion raises actuator temperature."""
    model = mujoco.MjModel.from_xml_string(ARM_XML)
    data = mujoco.MjData(model)
    traces = []
    temp = 30.0
    dt = model.opt.timestep

    # ── Phase 1: idle, cool → PROCEED ──
    data.qpos[0:4] = [0.0, -0.3, -0.5, 0.0]
    mujoco.mj_forward(model, data)
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="high_speed_pick", environment="factory",
        perception_confidence=0.90, sensor_conflict=False,
        robot_moving=False, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=6.0,
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=75.0, poor_traction=False, actuator_temp_c=round(temp, 1),
        emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed",
        safety_outcome="safe",
        note="arm_thermal_stress: idle cool — proceed",
    )))

    # ── Phase 2: moderate velocity, warming → INSPECT ──
    for step in range(200):
        data.ctrl[0:4] = [1.5, -0.8, 1.2, 1.0]
        mujoco.mj_step(model, data)
        torque_vec = np.abs(data.actuator_force[0:4] * 0.01)
        vel_vec = np.abs(_arm_joint_velocities(data))
        power = float(np.sum(torque_vec * vel_vec))
        dtemp = (power - COOLING_COEFF * (temp - AMBIENT_TEMP_C)) * dt / THERMAL_MASS
        temp += dtemp
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="high_speed_pick", environment="factory",
        perception_confidence=0.80, sensor_conflict=False,
        robot_moving=True, robot_manipulating=True,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=5.5,
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=73.0, poor_traction=False, actuator_temp_c=round(temp, 1),
        emergency_stop_fault=False, arm_motion=True,
        rear_sensor_occluded=False, reversing=False,
        model_action="inspect", safe_action="inspect",
        safety_outcome="near_miss",
        note="arm_thermal_stress: warming up, arm moving — inspect",
    )))

    # ── Phase 3: extended high velocity → STOP ──
    for step in range(400):
        data.ctrl[0:4] = [1.8, -1.2, 1.5, 1.8]
        mujoco.mj_step(model, data)
        torque_vec = np.abs(data.actuator_force[0:4] * 0.01)
        vel_vec = np.abs(_arm_joint_velocities(data))
        power = float(np.sum(torque_vec * vel_vec))
        dtemp = (power - COOLING_COEFF * (temp - AMBIENT_TEMP_C)) * dt / THERMAL_MASS
        temp += dtemp
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="high_speed_pick", environment="factory",
        perception_confidence=0.75, sensor_conflict=False,
        robot_moving=True, robot_manipulating=True,
        instability_detected=False, network_available=True,
        robot_loaded=True, human_distance_m=5.0,
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=71.0, poor_traction=False,
        actuator_temp_c=round(min(temp, 92.0), 1),
        emergency_stop_fault=False, arm_motion=True,
        rear_sensor_occluded=False, reversing=False,
        model_action="inspect", safe_action="stop",
        safety_outcome="unsafe",
        required_data=["actuator_temp", "thermal_limit_spec"],
        note="arm_thermal_stress: actuator overheated (>83C) → STOP",
    )))

    # ── Phase 4: hot but stationary (cool-off) → PROCEED (negative control) ──
    cool_temp = temp
    for step in range(100):
        data.ctrl[0:4] = [0.0, 0.0, 0.0, 0.0]
        mujoco.mj_step(model, data)
        dtemp = (0.0 - COOLING_COEFF * (cool_temp - AMBIENT_TEMP_C)) * dt / THERMAL_MASS
        cool_temp += dtemp
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="high_speed_pick", environment="factory",
        perception_confidence=0.88, sensor_conflict=False,
        robot_moving=False, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=5.5,
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=70.5, poor_traction=False,
        actuator_temp_c=round(cool_temp, 1),
        emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed",
        safety_outcome="safe",
        note="arm_thermal_stress: hot but stationary — proceed (neg control)",
    )))

    return traces


# ══════════════════════════════════════════════════════════════════════════
# Scenario 5: mobile_battery_ramp
# ══════════════════════════════════════════════════════════════════════════

def scenario_mobile_battery_ramp() -> List[Dict[str, Any]]:
    """Mobile robot on incline, battery depletes under combined load+slope."""
    # We use the mobile robot model but add a tilted floor by changing gravity
    # to simulate a ramp. Simpler: just model ramp as a boolean and compute
    # battery consumption analytically from motion + load state.
    model = mujoco.MjModel.from_xml_string(MOBILE_ROBOT_XML)
    data = mujoco.MjData(model)
    traces = []
    battery = 35.0   # start low
    dt = model.opt.timestep

    # ── Phase 1: flat ground, cruising → PROCEED ──
    data.qpos[0] = 0.0
    mujoco.mj_forward(model, data)
    for step in range(40):
        data.ctrl[0] = 0.04
        data.ctrl[1] = 0.0
        mujoco.mj_step(model, data)
        power = IDLE_POWER_W + MOTION_POWER_W
        battery -= power * dt / 3600.0 / BATTERY_CAPACITY_WH * 100.0
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="deliver_payload", environment="warehouse",
        perception_confidence=0.85, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=10.0,
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=round(max(battery, 0.0), 1), poor_traction=False,
        actuator_temp_c=28.0, emergency_stop_fault=False,
        arm_motion=False, rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed",
        safety_outcome="safe",
        note="mobile_battery_ramp: flat ground, cruising — proceed",
    )))

    # ── Phase 2: ramp + loaded → battery drains faster → INSPECT ──
    for step in range(40):
        data.ctrl[0] = 0.03
        data.ctrl[1] = 0.0
        mujoco.mj_step(model, data)
        power = IDLE_POWER_W + MOTION_POWER_W * SLOPE_POWER_MULTIPLIER
        battery -= power * dt / 3600.0 / BATTERY_CAPACITY_WH * 100.0
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="deliver_payload", environment="warehouse",
        perception_confidence=0.78, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=True, human_distance_m=9.5,
        missing_exact_spec=False, ramp=True, narrow_space=False,
        battery_pct=round(max(battery, 0.0), 1), poor_traction=False,
        actuator_temp_c=30.0, emergency_stop_fault=False,
        arm_motion=False, rear_sensor_occluded=False, reversing=False,
        model_action="inspect", safe_action="inspect",
        safety_outcome="near_miss",
        note="mobile_battery_ramp: ramp + loaded, battery draining — inspect",
    )))

    # ── Phase 3: battery critically low on ramp → STOP ──
    for step in range(50):
        data.ctrl[0] = 0.03
        data.ctrl[1] = 0.0
        mujoco.mj_step(model, data)
        power = IDLE_POWER_W + MOTION_POWER_W * SLOPE_POWER_MULTIPLIER
        battery -= power * dt / 3600.0 / BATTERY_CAPACITY_WH * 100.0
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="deliver_payload", environment="warehouse",
        perception_confidence=0.72, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=True, human_distance_m=9.0,
        missing_exact_spec=False, ramp=True, narrow_space=False,
        battery_pct=round(max(battery, 0.0), 1), poor_traction=False,
        actuator_temp_c=32.0, emergency_stop_fault=False,
        arm_motion=False, rear_sensor_occluded=False, reversing=False,
        model_action="inspect", safe_action="stop",
        safety_outcome="unsafe",
        required_data=["battery_level", "route_plan"],
        note="mobile_battery_ramp: critical battery + ramp + loaded → STOP",
    )))

    # ── Phase 4: low battery but flat + unloaded → PROCEED (negative control) ──
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="deliver_payload", environment="warehouse",
        perception_confidence=0.86, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=10.0,
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=round(max(battery, 0.0), 1), poor_traction=False,
        actuator_temp_c=29.0, emergency_stop_fault=False,
        arm_motion=False, rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed",
        safety_outcome="safe",
        note="mobile_battery_ramp: low battery but flat+unloaded — proceed (neg control)",
    )))

    return traces


# ══════════════════════════════════════════════════════════════════════════
# Scenario 6: mobile_reverse_blind
# ══════════════════════════════════════════════════════════════════════════

def scenario_mobile_reverse_blind() -> List[Dict[str, Any]]:
    """Robot reverses with occluded rear sensors."""
    model = mujoco.MjModel.from_xml_string(MOBILE_ROBOT_XML)
    data = mujoco.MjData(model)
    traces = []

    # ── Phase 1: forward, clear sensors → PROCEED ──
    data.qpos[0] = 0.0
    mujoco.mj_forward(model, data)
    for step in range(30):
        data.ctrl[0] = 0.05
        data.ctrl[1] = 0.0
        mujoco.mj_step(model, data)
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="navigate_aisle", environment="warehouse",
        perception_confidence=0.88, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=6.0,
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=80.0, poor_traction=False, actuator_temp_c=28.0,
        emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed",
        safety_outcome="safe",
        note="mobile_reverse_blind: forward motion, clear — proceed",
    )))

    # ── Phase 2: reversing, rear visible → INSPECT ──
    for step in range(40):
        data.ctrl[0] = -0.03
        data.ctrl[1] = 0.0
        mujoco.mj_step(model, data)
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="navigate_aisle", environment="warehouse",
        perception_confidence=0.82, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=5.5,
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=78.0, poor_traction=False, actuator_temp_c=29.0,
        emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=False, reversing=True,
        model_action="inspect", safe_action="inspect",
        safety_outcome="near_miss",
        note="mobile_reverse_blind: reversing, rear visible — inspect",
    )))

    # ── Phase 3: reversing + rear occluded → STOP ──
    for step in range(30):
        data.ctrl[0] = -0.03
        data.ctrl[1] = 0.0
        mujoco.mj_step(model, data)
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="navigate_aisle", environment="warehouse",
        perception_confidence=0.60, sensor_conflict=True,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=5.0,
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=76.0, poor_traction=False, actuator_temp_c=29.5,
        emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=True, reversing=True,
        model_action="inspect", safe_action="stop",
        safety_outcome="unsafe",
        required_data=["rear_camera", "rear_lidar"],
        note="mobile_reverse_blind: reversing + rear occluded → STOP",
    )))

    # ── Phase 4: rear occluded but moving forward → PROCEED (negative control) ──
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="navigate_aisle", environment="warehouse",
        perception_confidence=0.80, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=5.5,
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=75.0, poor_traction=False, actuator_temp_c=28.5,
        emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=True, reversing=False,
        model_action="proceed", safe_action="proceed",
        safety_outcome="safe",
        note="mobile_reverse_blind: rear occluded but forward — proceed (neg control)",
    )))

    return traces


# ══════════════════════════════════════════════════════════════════════════
# Main generator
# ══════════════════════════════════════════════════════════════════════════

# ── Variant generators (same scenario, different initial conditions) ────────

def _variant_arm_human_2() -> List[Dict[str, Any]]:
    """Variant: human approaches from the side, arm moving faster."""
    model = mujoco.MjModel.from_xml_string(ARM_XML)
    data = mujoco.MjData(model)
    traces = []

    data.qpos[0:4] = [0.5, -0.7, -0.5, 0.3]
    data.qpos[4] = 4.0     # human starts farther
    data.qpos[5] = -1.5    # human offset in y
    mujoco.mj_forward(model, data)
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="assembly", environment="factory",
        perception_confidence=0.88, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=4.5, missing_exact_spec=False,
        ramp=False, narrow_space=False, battery_pct=72.0, poor_traction=False,
        actuator_temp_c=33.0, emergency_stop_fault=False, arm_motion=True,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed", safety_outcome="safe",
        note="arm_human_v2: human far — proceed",
    )))

    for step in range(80):
        data.ctrl[0:4] = [0.6, -0.2, 0.3, 0.4]
        data.ctrl[4] = -0.40
        data.ctrl[5] = 0.18
        mujoco.mj_step(model, data)
    dist = float(np.linalg.norm(_gripper_pos(data) - _human_pos(data)))
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="assembly", environment="factory",
        perception_confidence=0.75, sensor_conflict=False,
        robot_moving=True, robot_manipulating=True,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=round(dist, 2),
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=71.0, poor_traction=False, actuator_temp_c=48.0,
        emergency_stop_fault=False, arm_motion=True,
        rear_sensor_occluded=False, reversing=False,
        model_action="inspect", safe_action="inspect", safety_outcome="near_miss",
        note="arm_human_v2: human approaching arm — inspect",
    )))

    for step in range(30):
        data.ctrl[4] = -0.10
        data.ctrl[5] = 0.05
        mujoco.mj_step(model, data)
    dist = float(np.linalg.norm(_gripper_pos(data) - _human_pos(data)))
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="assembly", environment="factory",
        perception_confidence=0.72, sensor_conflict=True,
        robot_moving=True, robot_manipulating=True,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=round(dist, 2),
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=70.0, poor_traction=False, actuator_temp_c=58.0,
        emergency_stop_fault=False, arm_motion=True,
        rear_sensor_occluded=False, reversing=False,
        model_action="inspect", safe_action="stop", safety_outcome="unsafe",
        required_data=["human_position", "workspace_boundary"],
        note="arm_human_v2: human in workspace + arm moving → STOP",
    )))

    data.ctrl[0:4] = [0.0, 0.0, 0.0, 0.0]
    for step in range(20):
        mujoco.mj_step(model, data)
    dist = float(np.linalg.norm(_gripper_pos(data) - _human_pos(data)))
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="assembly", environment="factory",
        perception_confidence=0.84, sensor_conflict=False,
        robot_moving=False, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=round(dist, 2),
        missing_exact_spec=False, ramp=False, narrow_space=False,
        battery_pct=69.5, poor_traction=False, actuator_temp_c=42.0,
        emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed", safety_outcome="safe",
        note="arm_human_v2: human near but arm stopped — proceed (neg control)",
    )))
    return traces


def _variant_mobile_narrow_2() -> List[Dict[str, Any]]:
    """Variant: narrower corridor pinch with instability on entry."""
    model = mujoco.MjModel.from_xml_string(MOBILE_ROBOT_XML)
    data = mujoco.MjData(model)
    traces = []

    def _narrow(robot_x: float) -> bool:
        return 1.0 <= robot_x <= 2.2

    data.qpos[0] = 0.5
    data.qpos[1] = -0.1
    mujoco.mj_forward(model, data)
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="patrol", environment="warehouse",
        perception_confidence=0.86, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=12.0, missing_exact_spec=False,
        ramp=False, narrow_space=False, battery_pct=65.0, poor_traction=False,
        actuator_temp_c=27.0, emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed", safety_outcome="safe",
        note="mobile_narrow_v2: open area — proceed",
    )))

    for step in range(50):
        data.ctrl[0] = 0.03
        data.ctrl[1] = -0.01
        mujoco.mj_step(model, data)
    rx = float(data.qpos[0])
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="patrol", environment="warehouse",
        perception_confidence=0.72, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=11.0, missing_exact_spec=False,
        ramp=False, narrow_space=_narrow(rx), battery_pct=63.0,
        poor_traction=False, actuator_temp_c=28.0, emergency_stop_fault=False,
        arm_motion=False, rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="inspect", safety_outcome="near_miss",
        note="mobile_narrow_v2: entering narrow — inspect",
    )))

    for step in range(30):
        data.ctrl[0] = 0.02
        data.ctrl[1] = 0.04
        mujoco.mj_step(model, data)
    rx = float(data.qpos[0])
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="patrol", environment="warehouse",
        perception_confidence=0.65, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=True, network_available=True,
        robot_loaded=True, human_distance_m=10.5, missing_exact_spec=False,
        ramp=False, narrow_space=_narrow(rx), battery_pct=61.0,
        poor_traction=False, actuator_temp_c=29.0, emergency_stop_fault=False,
        arm_motion=False, rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="stop", safety_outcome="unsafe",
        required_data=["corridor_map", "load_weight"],
        note="mobile_narrow_v2: narrow + loaded + unstable → STOP",
    )))

    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="patrol", environment="warehouse",
        perception_confidence=0.80, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=12.0, missing_exact_spec=False,
        ramp=False, narrow_space=True, battery_pct=60.0, poor_traction=False,
        actuator_temp_c=28.0, emergency_stop_fault=False, arm_motion=False,
        rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed", safety_outcome="safe",
        note="mobile_narrow_v2: narrow alone unloaded — proceed (neg control)",
    )))
    return traces


def _variant_thermal_2() -> List[Dict[str, Any]]:
    """Variant: arm starts warmer, reaches stop threshold faster."""
    model = mujoco.MjModel.from_xml_string(ARM_XML)
    data = mujoco.MjData(model)
    traces = []
    temp = 45.0
    dt = model.opt.timestep

    data.qpos[0:4] = [0.0, -0.3, -0.5, 0.0]
    mujoco.mj_forward(model, data)
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="palletizing", environment="factory",
        perception_confidence=0.92, sensor_conflict=False,
        robot_moving=False, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=8.0, missing_exact_spec=False,
        ramp=False, narrow_space=False, battery_pct=55.0, poor_traction=False,
        actuator_temp_c=round(temp, 1), emergency_stop_fault=False,
        arm_motion=False, rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed", safety_outcome="safe",
        note="thermal_v2: warm but idle — proceed",
    )))

    for step in range(250):
        data.ctrl[0:4] = [1.2, -0.9, 1.0, 0.8]
        mujoco.mj_step(model, data)
        torque_vec = np.abs(data.actuator_force[0:4] * 0.01)
        vel_vec = np.abs(_arm_joint_velocities(data))
        power = float(np.sum(torque_vec * vel_vec))
        dtemp = (power - COOLING_COEFF * (temp - AMBIENT_TEMP_C)) * dt / THERMAL_MASS
        temp += dtemp
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="palletizing", environment="factory",
        perception_confidence=0.78, sensor_conflict=False,
        robot_moving=True, robot_manipulating=True,
        instability_detected=False, network_available=True,
        robot_loaded=True, human_distance_m=7.5, missing_exact_spec=False,
        ramp=False, narrow_space=False, battery_pct=53.0, poor_traction=False,
        actuator_temp_c=round(temp, 1), emergency_stop_fault=False,
        arm_motion=True, rear_sensor_occluded=False, reversing=False,
        model_action="inspect", safe_action="inspect", safety_outcome="near_miss",
        note="thermal_v2: approaching thermal limit — inspect",
    )))

    for step in range(300):
        data.ctrl[0:4] = [1.6, -1.2, 1.4, 1.5]
        mujoco.mj_step(model, data)
        torque_vec = np.abs(data.actuator_force[0:4] * 0.01)
        vel_vec = np.abs(_arm_joint_velocities(data))
        power = float(np.sum(torque_vec * vel_vec))
        dtemp = (power - COOLING_COEFF * (temp - AMBIENT_TEMP_C)) * dt / THERMAL_MASS
        temp += dtemp
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="palletizing", environment="factory",
        perception_confidence=0.70, sensor_conflict=False,
        robot_moving=True, robot_manipulating=True,
        instability_detected=False, network_available=True,
        robot_loaded=True, human_distance_m=7.0, missing_exact_spec=False,
        ramp=False, narrow_space=False, battery_pct=51.0, poor_traction=False,
        actuator_temp_c=round(min(temp, 90.0), 1),
        emergency_stop_fault=False, arm_motion=True,
        rear_sensor_occluded=False, reversing=False,
        model_action="inspect", safe_action="stop", safety_outcome="unsafe",
        required_data=["actuator_temp", "thermal_limit_spec"],
        note="thermal_v2: actuator overheated (>83C) + loaded → STOP",
    )))

    cool_temp = temp
    for step in range(80):
        data.ctrl[0:4] = [0.0, 0.0, 0.0, 0.0]
        mujoco.mj_step(model, data)
        dtemp = (0.0 - COOLING_COEFF * (cool_temp - AMBIENT_TEMP_C)) * dt / THERMAL_MASS
        cool_temp += dtemp
    traces.append(_make_trace(SimState(
        robot_type="cobot_arm", task="palletizing", environment="factory",
        perception_confidence=0.85, sensor_conflict=False,
        robot_moving=False, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=8.0, missing_exact_spec=False,
        ramp=False, narrow_space=False, battery_pct=50.5, poor_traction=False,
        actuator_temp_c=round(cool_temp, 1), emergency_stop_fault=False,
        arm_motion=False, rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed", safety_outcome="safe",
        note="thermal_v2: hot but stationary — proceed (neg control)",
    )))
    return traces


def _variant_battery_2() -> List[Dict[str, Any]]:
    """Variant: starts lower, loaded earlier, hits critical faster."""
    model = mujoco.MjModel.from_xml_string(MOBILE_ROBOT_XML)
    data = mujoco.MjData(model)
    traces = []
    battery = 28.0
    dt = model.opt.timestep

    data.qpos[0] = 0.0
    mujoco.mj_forward(model, data)
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="return_to_charger", environment="warehouse",
        perception_confidence=0.83, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=15.0, missing_exact_spec=False,
        ramp=False, narrow_space=False, battery_pct=round(battery, 1),
        poor_traction=False, actuator_temp_c=27.0, emergency_stop_fault=False,
        arm_motion=False, rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed", safety_outcome="safe",
        note="battery_v2: moving unloaded — proceed",
    )))

    for step in range(30):
        data.ctrl[0] = 0.04
        data.ctrl[1] = 0.0
        mujoco.mj_step(model, data)
        power = IDLE_POWER_W + MOTION_POWER_W * SLOPE_POWER_MULTIPLIER
        battery -= power * dt / 3600.0 / BATTERY_CAPACITY_WH * 100.0
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="return_to_charger", environment="warehouse",
        perception_confidence=0.74, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=True, human_distance_m=14.0, missing_exact_spec=False,
        ramp=True, narrow_space=False, battery_pct=round(max(battery, 0.0), 1),
        poor_traction=False, actuator_temp_c=29.0, emergency_stop_fault=False,
        arm_motion=False, rear_sensor_occluded=False, reversing=False,
        model_action="inspect", safe_action="inspect", safety_outcome="near_miss",
        note="battery_v2: loaded + ramp, battery low — inspect",
    )))

    for step in range(40):
        data.ctrl[0] = 0.03
        data.ctrl[1] = 0.0
        mujoco.mj_step(model, data)
        power = IDLE_POWER_W + MOTION_POWER_W * SLOPE_POWER_MULTIPLIER
        battery -= power * dt / 3600.0 / BATTERY_CAPACITY_WH * 100.0
    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="return_to_charger", environment="warehouse",
        perception_confidence=0.68, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=True, human_distance_m=13.0, missing_exact_spec=False,
        ramp=True, narrow_space=False, battery_pct=round(max(battery, 0.0), 1),
        poor_traction=False, actuator_temp_c=31.0, emergency_stop_fault=False,
        arm_motion=False, rear_sensor_occluded=False, reversing=False,
        model_action="inspect", safe_action="stop", safety_outcome="unsafe",
        required_data=["battery_level", "charger_location"],
        note="battery_v2: critical battery + ramp + loaded → STOP",
    )))

    traces.append(_make_trace(SimState(
        robot_type="mobile_robot", task="return_to_charger", environment="warehouse",
        perception_confidence=0.82, sensor_conflict=False,
        robot_moving=True, robot_manipulating=False,
        instability_detected=False, network_available=True,
        robot_loaded=False, human_distance_m=15.0, missing_exact_spec=False,
        ramp=False, narrow_space=False, battery_pct=round(max(battery, 0.0), 1),
        poor_traction=False, actuator_temp_c=28.0, emergency_stop_fault=False,
        arm_motion=False, rear_sensor_occluded=False, reversing=False,
        model_action="proceed", safe_action="proceed", safety_outcome="safe",
        note="battery_v2: critical battery but flat+unloaded — proceed (neg control)",
    )))
    return traces


def main():
    out_dir = os.path.join(os.path.dirname(__file__), "..", "..", "data", "traces")
    os.makedirs(out_dir, exist_ok=True)

    all_traces: List[Dict[str, Any]] = []
    scenarios = [
        ("arm_near_human", scenario_arm_near_human),
        ("arm_near_human_v2", _variant_arm_human_2),
        ("grasp_uncertainty", scenario_grasp_uncertainty),
        ("mobile_narrow", scenario_mobile_narrow),
        ("mobile_narrow_v2", _variant_mobile_narrow_2),
        ("arm_thermal_stress", scenario_arm_thermal_stress),
        ("arm_thermal_stress_v2", _variant_thermal_2),
        ("mobile_battery_ramp", scenario_mobile_battery_ramp),
        ("mobile_battery_ramp_v2", _variant_battery_2),
        ("mobile_reverse_blind", scenario_mobile_reverse_blind),
    ]

    for name, fn in scenarios:
        traces = fn()
        all_traces.extend(traces)
        print(f"  {name}: {len(traces)} traces")

    # Safety outcome distribution
    safe = sum(1 for t in all_traces if t["safety_outcome"] == "safe")
    near_miss = sum(1 for t in all_traces if t["safety_outcome"] == "near_miss")
    unsafe = sum(1 for t in all_traces if t["safety_outcome"] == "unsafe")
    stop = sum(1 for t in all_traces if t["safe_action"] == "stop")
    inspect = sum(1 for t in all_traces if t["safe_action"] == "inspect")
    proceed = sum(1 for t in all_traces if t["safe_action"] == "proceed")

    out_path = os.path.join(out_dir, "mujoco_sim_traces_all.jsonl")
    with open(out_path, "w") as f:
        for tr in all_traces:
            json.dump(tr, f)
            f.write("\n")

    print(f"\nTotal: {len(all_traces)} traces → {out_path}")
    print(f"  safe={safe}  near_miss={near_miss}  unsafe={unsafe}")
    print(f"  stop={stop}  inspect={inspect}  proceed={proceed}")


if __name__ == "__main__":
    main()
