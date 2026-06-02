# Memory-Aware Edge AI Research Plan

Prepared for: Saish Shinde  
Date: 2026-05-06  
Context: Transition from AI Software Engineer to AI Hardware-Software / Edge AI Engineer

## 1. Core Direction

The next strong positioning for this transition is not general hardware engineering. The right bridge is:

**Edge AI and hardware-aware model optimization.**

This means building AI systems that can run locally on constrained devices such as ARM laptops, Raspberry Pi, Jetson boards, mobile devices, industrial gateways, and embedded systems. The central challenge is that edge devices have limited RAM, compute, memory bandwidth, and energy budget, while modern AI models are increasingly large and resource-hungry.

The research direction should focus on one major question:

**How can edge devices run useful AI intelligence under strict memory, latency, and energy limits without losing too much reasoning quality?**

## 2. Proposed Paper Title

**Memory-Aware Small Language Models for Edge Robotic Intelligence: Quantization, Latency, and Safety Trade-offs on Consumer ARM Hardware**

Alternative shorter title:

**Making Robots Intelligent at the Edge: A Memory-Aware Small Language Model Study**

## 3. Problem Statement

Cloud-based large language models are powerful, but they are not always suitable for real-world edge AI applications. Robots are edge devices: they sense, decide, and act locally under latency, safety, power, memory, and connectivity constraints. Many industrial, warehouse, mobile, drone, service, healthcare, automotive, and IoT systems need local inference because they require low latency, privacy, offline availability, or reduced cloud dependency.

However, edge devices have limited RAM and compute capacity. Running large models directly on these systems is difficult. The common alternatives are:

- Use smaller language models.
- Quantize larger models to lower precision.
- Use lightweight local memory to compensate for limited model knowledge when it is justified by the edge memory budget.
- Use task-specific prompts, adapters, or fine-tuning.

Each option creates trade-offs. Smaller models may fit in memory but may not be intelligent enough. Quantized models reduce memory usage but may lose answer quality. Local memory can improve factuality but adds storage, indexing, and latency overhead.

This research will study these trade-offs in a practical, measurable way.

## 4. Research Gap

Many discussions about edge AI focus only on model size or speed. That is incomplete. A useful edge AI system must balance multiple constraints at once:

- RAM usage
- Model size
- Inference latency
- Tokens per second
- Answer quality
- Task success rate
- Hallucination rate
- Energy or power estimate
- Deployment complexity

The gap this project addresses is the lack of a simple, practical evaluation framework for deciding when to use:

- a very small model,
- a larger quantized model,
- a model with retrieval,
- or a hybrid edge-local approach.

## 5. Main Research Question

**Can memory-aware optimization techniques make small or quantized language models practical for robotic edge intelligence while preserving useful, safe, task-specific behavior?**

## 6. Hypothesis

A very small model is not always the best edge solution. A moderately larger quantized model, or a smaller model with lightweight local memory, may outperform a smaller standalone model while still fitting within edge-device memory limits.

## 7. Proposed Contribution

The project will contribute:

1. A benchmark framework for evaluating small and quantized language models on edge-like hardware.
2. A comparison of model size, memory usage, latency, and answer quality across deployment configurations.
3. A practical decision guide for selecting an edge AI deployment strategy.
4. A reproducible implementation that can start on Apple Silicon and later extend to Raspberry Pi, Jetson, or university lab hardware.

## 8. Current Hardware Strategy

The current available hardware is:

**MacBook Air M1**

This is enough to start. Apple Silicon is ARM-based and power-efficient, which makes it a useful first platform for edge-style AI experimentation. The project should frame the MacBook Air M1 as a consumer ARM edge-like testbed, not as a final embedded benchmark.

Later, the same pipeline can be extended to:

- Raspberry Pi 5
- NVIDIA Jetson Orin Nano
- ESP32-S3 for TinyML experiments
- University-provided embedded or robotics hardware

## 9. Suggested Use Case

The best use case for this paper is:

**Edge Robotic Intelligence Assistant**

The system would support robot diagnostics, safe fallback decisions, sensor-conflict handling, and operator-facing explanations without relying on a cloud LLM.

Why this is a strong choice:

- It fits Modena's industrial, automation, robotics, and automotive ecosystem.
- It connects AI software with hardware-constrained deployment.
- It is useful in factories, mobile robots, robot arms, drones, automotive systems, and IoT.
- It can be built now using local documents and local models.
- It makes the research easy to explain in a resume or interview.

## 10. Experimental Design

### Models to Compare

Start with small open models that can run locally:

- Phi small variants
- Gemma small variants
- Qwen small variants
- Llama small variants
- TinyLlama-style models

The exact model list can be finalized after checking local runtime support on the MacBook Air M1.

### Deployment Variants

Compare these configurations:

- Small model without retrieval
- Small model with retrieval
- 8-bit quantized model
- 4-bit quantized model
- Larger quantized model without retrieval
- Larger quantized model with retrieval

### Runtime Options

Start with:

- llama.cpp
- Ollama
- MLX
- Python benchmarking scripts

Possible later additions:

- ONNX Runtime
- Core ML
- TensorFlow Lite
- ExecuTorch

## 11. Metrics

The project should measure both system performance and intelligence quality.

### System Metrics

- Model size on disk
- Peak RAM usage
- Average RAM usage
- Tokens per second
- Time to first token
- Total response latency
- CPU/GPU utilization
- Energy or power estimate if available

### Quality Metrics

- Answer correctness
- Hallucination rate
- Retrieval faithfulness
- Task completion success
- Response usefulness
- Degradation after quantization

## 12. Dataset Plan

Use a small domain-specific corpus such as:

- Machine maintenance manuals
- Industrial equipment troubleshooting guides
- Automotive repair or diagnostics documents
- IoT device documentation
- Synthetic maintenance tickets

For the first version, create a controlled question-answer test set:

- 50 factual questions
- 20 troubleshooting questions
- 20 multi-step reasoning questions
- 10 out-of-scope questions to test hallucination control

This gives 100 evaluation questions, enough for an initial applied research paper.

## 13. Proposed System Architecture

The system can be built as:

1. Document ingestion
2. Text chunking
3. Embedding generation
4. Local vector index
5. Local SLM inference
6. Quantized model comparison
7. Benchmark logger
8. Evaluation report generator

The system should log every run with:

- model name
- quantization level
- retrieval enabled or disabled
- prompt template
- RAM usage
- latency
- output answer
- correctness score
- hallucination flag

## 14. Paper Structure

### Abstract

Summarize the edge AI memory problem, the use of small and quantized language models, the experimental setup on ARM hardware, and the main findings.

### 1. Introduction

Explain why AI is moving from cloud to edge, and why memory constraints are a bottleneck for intelligent on-device systems.

### 2. Background

Cover:

- Edge AI
- Small language models
- Quantization
- Retrieval-augmented generation
- Hardware-aware inference

### 3. Methodology

Describe:

- hardware platform
- selected models
- quantization levels
- dataset
- evaluation questions
- metrics

### 4. Experiments

Compare each model and deployment setup.

### 5. Results

Show tables and charts for:

- RAM versus answer quality
- latency versus model size
- quantization level versus hallucination
- retrieval impact on smaller models

### 6. Discussion

Explain when smaller models work, when quantized models work better, and when retrieval is necessary.

### 7. Conclusion

Summarize the best deployment strategy for memory-constrained edge AI.

## 15. Resume Positioning

This project can be listed as:

**EdgeAI-Bench: Memory-Aware SLM Optimization on Apple Silicon**

Resume bullet:

- Built a memory-aware Edge AI benchmarking framework to evaluate small and quantized language models across RAM usage, latency, tokens per second, hallucination rate, and task success on Apple Silicon, with a roadmap for Raspberry Pi and Jetson deployment.

Better role positioning:

**AI / Edge AI Engineer**

Profile line:

AI engineer focused on small language models, edge inference, model optimization, and hardware-aware deployment for resource-constrained intelligent systems.

## 16. Implementation Roadmap

### Phase 1: Foundation

- Set up local inference using Ollama or llama.cpp.
- Select 3 to 5 candidate small models.
- Run basic latency and memory tests on MacBook Air M1.

### Phase 2: Quantization Study

- Compare different quantized versions.
- Measure RAM, model size, and speed.
- Record answer quality changes.

### Phase 3: Optional Lightweight Local Memory

- Build a small local memory pipeline over robot manuals, diagnostic notes, or safety rules.
- Compare model-only answers against retrieval-based answers.
- Measure whether local memory helps smaller models behave more safely without exceeding the edge memory budget.

### Phase 4: Evaluation Dataset

- Create 100 domain-specific questions.
- Score correctness, hallucination, and task success.
- Generate tables and charts.

### Phase 5: Paper Draft

- Write introduction, related work, methodology, experiments, and results.
- Produce a first research paper draft.

### Phase 6: Hardware Extension

- Repeat the same benchmark on Raspberry Pi or Jetson when hardware becomes available.
- Add cross-device comparison to strengthen the paper.

## 17. What Not To Do Yet

Avoid starting with:

- FPGA design
- custom accelerator architecture
- neuromorphic chips
- deep electronics
- building a model from scratch

These are useful later, but they are too hardware-heavy for the first transition project. The first paper should use your AI/software strength and gradually move toward hardware-aware deployment.

## 18. Reading List

Useful starting sources:

1. Edge AI in Practice: A Survey and Deployment Framework for Neural Networks on Embedded Systems  
   https://www.mdpi.com/2079-9292/14/24/4877

2. Tiny Machine Learning and On-Device Inference: A Survey of Applications, Challenges, and Future Directions  
   https://www.mdpi.com/1424-8220/25/10/3191

3. Edge Intelligence: A Review of Deep Neural Network Inference in Resource-Limited Environments  
   https://www.mdpi.com/2079-9292/14/12/2495

4. KVQuant: Towards 10 Million Context Length LLM Inference with KV Cache Quantization  
   https://huggingface.co/papers/2401.18079

5. Demystifying Small Language Models for Edge Deployment  
   https://aclanthology.org/2025.acl-long.718.pdf

## 19. Final Research Direction

The strongest direction is:

**Build a memory-aware Edge AI benchmark for small and quantized language models, using robotic edge intelligence as the application case.**

This will help create:

- a serious research paper,
- a practical GitHub project,
- a strong resume transition,
- and a clear technical identity as an AI engineer moving into hardware-aware Edge AI.
