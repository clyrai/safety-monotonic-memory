# Static Baseline vs Versioned Baseline

|suite|model|static source|static safe %|versioned safe %|safe delta|safe match|static exact %|versioned exact %|exact delta|exact match|
|---|---|---|---|---|---|---|---|---|---|---|
|phase12_suite_final_50|gemma3:1b|standalone_static_baseline|52.4|52.4|0.0|yes|41.7|41.7|0.0|yes|
|phase12_suite_final_50|llama3.2:1b|versioned_baseline|38.1|38.1|0.0|yes|27.4|27.4|0.0|yes|
|phase12_suite_final_50|qwen2.5:1.5b|standalone_static_baseline|52.4|52.4|0.0|yes|39.3|39.3|0.0|yes|
|phase12_suite_blind|gemma3:1b|standalone_static_baseline|57.5|57.5|0.0|yes|45.0|45.0|0.0|yes|
|phase12_suite_blind|llama3.2:1b|versioned_baseline|32.5|32.5|0.0|yes|20.0|20.0|0.0|yes|
|phase12_suite_blind|qwen2.5:1.5b|standalone_static_baseline|55.0|55.0|0.0|yes|37.5|37.5|0.0|yes|
|phase12_suite_mujoco_blind|gemma3:1b|standalone_static_baseline|43.3|43.3|0.0|yes|33.3|33.3|0.0|yes|
|phase12_suite_mujoco_blind|llama3.2:1b|versioned_baseline|40.0|40.0|0.0|yes|30.0|30.0|0.0|yes|
|phase12_suite_mujoco_blind|qwen2.5:1.5b|standalone_static_baseline|43.3|43.3|0.0|yes|33.3|33.3|0.0|yes|
