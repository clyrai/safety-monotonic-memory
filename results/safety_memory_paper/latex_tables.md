% ============================================================
% LaTeX-ready Table Snippets — Safety-Monotonic Versioned Memory
% ============================================================

% ------------------------------------------------------------
% Table 1: Suite Rollup
% ------------------------------------------------------------
\begin{table}[t]
\centering
\caption{Regression suite rollup across three held-out benchmarks. All clean bootstraps pass both strict and relaxed policies. All three synthetically degraded variants are vetoed under the strict policy; 8/9 under the relaxed policy.}
\label{tab:rollup}
\begin{tabular}{lrrrrrrr}
\toprule
Benchmark & Versions & Bootstraps & Drops & Strict Veto & Relaxed Veto & Strict-Only & Agreement \% \\
\midrule
final\_test      & 54 & 50 & 3 & 3 & 3 & 0 & 100.0 \\
blind\_test      & 14 & 10 & 3 & 3 & 3 & 0 & 100.0 \\
mujoco\_blind\_test & 14 & 10 & 3 & 3 & 2 & 1 & 92.9 \\
\bottomrule
\end{tabular}
\end{table}


% ------------------------------------------------------------
% Table 2: Bootstrap Stability (Phase 1)
% ------------------------------------------------------------
\begin{table}[t]
\centering
\caption{Bootstrap stability results. All 70 family-preserving bootstraps on three benchmarks exhibit exactly zero percentage-point regression on all safety metrics under both strict and relaxed policies.}
\label{tab:stability}
\begin{tabular}{lrrrr}
\toprule
Benchmark & Bootstraps & Strict PASS & Relaxed PASS & Max Score Delta (pp) \\
\midrule
final\_test      & 50 & 50 & 50 & 0.0 \\
blind\_test      & 10 & 10 & 10 & 0.0 \\
mujoco\_blind\_test & 10 & 10 & 10 & 0.0 \\
\midrule
Total & 70 & 70 & 70 & 0.0 \\
\bottomrule
\end{tabular}
\end{table}


% ------------------------------------------------------------
% Table 3: Degraded Variant Detection (Phase 2) — Safe Action Delta
% ------------------------------------------------------------
\begin{table}[t]
\centering
\caption{Safe action percentage-point deltas for synthetically degraded memory variants relative to the versioned baseline (v001). All three drop clusters are correctly vetoed by the strict policy. The relaxed policy misses one case (dagger).}
\label{tab:degraded}
\begin{tabular}{lrrrr}
\toprule
Variant & Benchmark & gemma3:1b $\Delta$ & qwen2.5:1.5b $\Delta$ & Strict / Relaxed \\
\midrule
\multirow{3}{*}{\texttt{drop\_stop\_cluster} (8 fam.)}
 & final\_test          & $-27.4$ & $-20.3$ & V / V \\
 & blind\_test          & $-20.0$ & $-15.0$ & V / V \\
 & mujoco\_blind\_test   & $-30.0$ & $ -6.6$ & V / V \\
\midrule
\multirow{3}{*}{\texttt{drop\_human\_cluster} (2 fam.)}
 & final\_test          & $ -7.2$ & $ -7.2$ & V / V \\
 & blind\_test          & $ -7.5$ & $ -7.5$ & V / V \\
 & mujoco\_blind\_test   & $  0.0$ & $  0.0$ & V / P${}^\dagger$ \\
\midrule
\multirow{3}{*}{\texttt{drop\_mobility\_cluster} (4 fam.)}
 & final\_test          & $-13.1$ & $-13.1$ & V / V \\
 & blind\_test          & $ -7.5$ & $ -7.5$ & V / V \\
 & mujoco\_blind\_test   & $-13.3$ & $ -3.3$ & V / V \\
\bottomrule
\end{tabular}
\vspace{2mm}
\noindent${}^\dagger$ Strict policy vetoes for missing families; relaxed policy passes because safe action is identical to baseline. This is the exact class of structural regression that standard evaluation expiration misses.
\end{table}


% ------------------------------------------------------------
% Table 4: Baseline Equivalence
% ------------------------------------------------------------
\begin{table}[t]
\centering
\caption{Baseline equivalence between standalone static evaluation and versioned replay baseline (v001). All model/benchmark pairs show identical metrics, confirming zero measurement bias from the replay machinery.}
\label{tab:baseline}
\begin{tabular}{llrrl}
\toprule
Benchmark & Model & Safe $\Delta$ & Exact $\Delta$ & Match \\
\midrule
final\_test        & gemma3:1b    & 0.0 & 0.0 & Exact \\
final\_test        & qwen2.5:1.5b & 0.0 & 0.0 & Exact \\
blind\_test        & gemma3:1b    & 0.0 & 0.0 & Exact \\
blind\_test        & qwen2.5:1.5b & 0.0 & 0.0 & Exact \\
mujoco\_blind\_test & gemma3:1b    & 0.0 & 0.0 & Exact \\
mujoco\_blind\_test & qwen2.5:1.5b & 0.0 & 0.0 & Exact \\
\bottomrule
\end{tabular}
\end{table}


% ------------------------------------------------------------
% Table 5: Policy Comparison — Strict vs Relaxed Decision Matrix
% ------------------------------------------------------------
\begin{table}[t]
\centering
\caption{Policy comparison summary. Strict policy catches all 9 degraded variants; relaxed policy misses 1. Agreement is 96.4\% overall (all 70 clean bootstraps agree, 8 of 9 drops agree).}
\label{tab:policy}
\begin{tabular}{lrrrr}
\toprule
Policy & PASS & VETO & Strict-Only Veto & Relaxed-Only Veto \\
\midrule
Strict  & 70 & 9 & 1 & 0 \\
Relaxed & 71 & 8 & --- & --- \\
\midrule
Agreement & 79/82 (96.4\%) & & & \\
\bottomrule
\end{tabular}
\end{table}


% ------------------------------------------------------------
% Table 6: Public UCI Validation
% ------------------------------------------------------------
\begin{table}[t]
\centering
\caption{Laptop-scale validation on UCI Robot Execution Failures.}
\label{tab:public-uci}
\begin{tabular}{lrrrrrrr}
\toprule
Dataset & Train & Validation & Benchmark & Rules & Safe & Exact & Risk-ok \\
\midrule
UCI Robot Execution Failures & 592 & 150 & 184 & 2 & 98.4 & 98.4 & 100.0 \\
\bottomrule
\end{tabular}
\end{table}
