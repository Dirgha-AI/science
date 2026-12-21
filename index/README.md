# Dirgha Science — AI Training Index

**Last verified:** 2026-12-21 (sections 01-06: 2026-12-20) · **583 entries** · **394 unique GitHub repos, all resolved, 0 dead links** · 428 GitHub-backed rows

An index of libraries, frameworks, trainers, recipes, datasets, reports and benchmarks for training AI models:
text and multimodal LLMs from pretraining through post-training, small / specialized / tool-use / workflow LLMs,
audio and voice, vision / image / video, and computer-use / robotics action (VLA) models.
Section 07 extends the index to inference engineering: serving engines and runtimes, kernels, quantization, speculative decoding, KV-cache memory, constrained decoding, compilers, routers, multi-LoRA serving and benchmarks.

## Cite this

> Dirgha Science — AI Training Index, v2026.12 (verified 2026-12-20; section 07 verified 2026-12-21),
> https://github.com/Dirgha-AI/science/tree/master/index

## Contents

| # | Section | Entries | Covers |
|---|---|---:|---|
| 01 | [LLM pretraining](#01--llm-pretraining) | 80 | Pretraining frameworks and distributed training, kernels and precision, data pipelines and tokenizers, pretraining recipes, frontier-lab repos and public reports, and evaluation harnesses. |
| 02 | [Post-training, fine-tuning & RL](#02--post-training-fine-tuning--rl) | 90 | Trainers and frameworks, PEFT/LoRA and memory tooling, RL and preference optimisation, synthetic data and distillation, SFT/preference datasets, and recipes, reports and papers. |
| 03 | [Small, tool-use & workflow LLMs](#03--small-tool-use--workflow-llms) | 70 | Small-language-model training recipes and from-scratch repos, tool-use / function-calling / agent LLM training, datasets and benchmarks, and reports. |
| 04 | [Audio, voice & speech](#04--audio-voice--speech) | 85 | ASR and speech training toolkits, speech/audio LLMs, TTS, voice cloning and music/audio generation, audio encoders, datasets and reports. |
| 05 | [Vision, image & video](#05--vision-image--video) | 85 | Image generation and diffusion/flow-matching training, vision-language (VLM) training, video and world-model training, datasets and reports. |
| 06 | [Computer-use, robotics & action (VLA)](#06--computer-use-robotics--action-vla) | 80 | Robotics / VLA training frameworks, computer-use / GUI agent training, datasets, benchmarks and environments, and reports and papers. |
| 07 | [Inference engineering](#07--inference-engineering) | 93 | Serving engines and runtimes, attention and GEMM kernels, quantization, speculative decoding, KV-cache and long-context memory, constrained decoding, compilers, routers, multi-LoRA serving, benchmarks and research references. |

## How entries are verified

- Every GitHub URL is resolved with `gh api repos/<owner>/<repo>` on the verification date; the result is
  recorded in [`link-check.json`](link-check.json). Links use GitHub's canonical `full_name` (org moves and
  redirects are resolved). A repository that does not resolve is dropped, not guessed.
- **Stars** are GitHub `stargazers_count` on the verification date; `-` marks a non-GitHub resource
  (arXiv paper, Hugging Face dataset, vendor report, awesome list).
- arXiv IDs were title-checked through the arXiv API; Hugging Face dataset URLs through the HF API.
- The canonical machine-readable data is [`entries.json`](entries.json). `README.md` is the human view and
  `entries.json` the data; `build_lists.py --check` proves they agree offline.
- Every GitHub entry is pinned to the HEAD commit seen at verification in
  [`snapshots/manifest.jsonl`](snapshots/manifest.jsonl): owner/repo, commit SHA and date, default branch,
  description, license, stars, topics, repository size and README hash. The commit-pinned record lets an
  entry be recovered from that exact revision even if the repository later moves, renames or disappears.

## Entry format

Each table row is `| Name | Link | Type | What it is (1 line) | Stars |`. `Type` is one of Library, Framework,
Trainer, Kernel, Tool, Recipe, Dataset, Report, Paper, Benchmark or List.

## Maintainers

- Refresh links and stars: `python index/build_lists.py` (needs the `gh` CLI authenticated).
- Re-pin commits and refresh snapshots: `python index/snapshot.py --archive-dir <dir>` (also updates
  `snapshots/manifest.jsonl` and the `head_sha` fields in `entries.json`).
- Offline consistency check: `python index/build_lists.py --check`.
- Add or correct an entry: see [`CONTRIBUTING.md`](CONTRIBUTING.md).

## License

Documentation and scripts: Apache-2.0 (root [LICENSE](../LICENSE)). Data in this directory
(`entries.json`, `link-check.json`, and the tables in this README): CC0-1.0 - see [`LICENSE-DATA`](LICENSE-DATA).
Sources and companions: [`SOURCES.md`](SOURCES.md).

---

## 01 · LLM pretraining

Pretraining frameworks and distributed training, kernels and precision, data pipelines and tokenizers, pretraining recipes, frontier-lab repos and public reports, and evaluation harnesses.

### A. Libraries & frameworks

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| Megatron-LM / Megatron Core | https://github.com/NVIDIA/Megatron-LM | Framework | NVIDIA's large-scale transformer training stack: Megatron Core TP/PP/DP/EP/CP parallelism, FP8/FP4 and MoE building blocks. | 18823 |
| DeepSpeed | https://github.com/deepspeedai/DeepSpeed | Framework | Microsoft's distributed training library: ZeRO sharding, pipeline/tensor parallelism, MoE and CPU/NVMe offload for very large models. | 43462 |
| NVIDIA NeMo | https://github.com/NVIDIA-NeMo/Speech | Framework | NVIDIA's end-to-end framework for LLM, multimodal and speech training; the former NVIDIA/NeMo repository now resolves to this full name. | 18852 |
| TorchTitan | https://github.com/pytorch/torchtitan | Framework | PyTorch-native pretraining platform composing FSDP2, TP, PP, CP and EP through DeviceMesh/DTensor, with DeepSeek, Qwen, Kimi and Llama recipes. | 6107 |
| Nanotron | https://github.com/huggingface/nanotron | Library | Hugging Face's minimal 3D-parallel (TP/PP/DP) pretraining library used for SmolLM and StarCoder-scale runs. | 2890 |
| Megatron-Bridge | https://github.com/NVIDIA-NeMo/Megatron-Bridge | Library | Bidirectional Hugging Face to Megatron checkpoint conversion with production-ready training recipes. | 1031 |
| Olmo-core | https://github.com/allenai/Olmo-core | Library | PyTorch training building blocks behind the OLMo family, including the Olmo-core 3 large-MoE DDP stack. | 1889 |
| GPT-NeoX | https://github.com/EleutherAI/gpt-neox | Library | EleutherAI's Megatron-derived codebase for training GPT-NeoX/Pythia-style models. | 7478 |
| MaxText | https://github.com/AI-Hypercomputer/maxtext | Framework | High-performance JAX training stack for TPU and GPU clusters from Google's AI Hypercomputer team. | 2508 |
| Levanter | https://github.com/marin-community/levanter | Library | JAX-based training library (Stanford/Marin) for reproducible foundation-model runs, now under the Marin community org. | 723 |
| LitGPT | https://github.com/Lightning-AI/litgpt | Library | Lightning's readable from-scratch implementations and recipes for pretraining and finetuning 20+ open LLMs. | 13794 |
| torchtune | https://github.com/meta-pytorch/torchtune | Library | PyTorch-native library of modular training recipes for LLMs, from pretraining through alignment (now under meta-pytorch). | 5840 |
| FairScale | https://github.com/facebookresearch/fairscale | Library | Meta's PyTorch extensions for high-performance and large-scale training (FSDP, sharded data parallel, pipeline parallel). | 3405 |
| Megatron-DeepSpeed | https://github.com/bigscience-workshop/Megatron-DeepSpeed | Framework | BigScience's fusion of Megatron and DeepSpeed used to train the BLOOM 176B model. | 1449 |
| PyTorch (FSDP2 / torch.distributed) | https://github.com/pytorch/pytorch | Framework | Core PyTorch: FSDP2, torch.distributed, DTensor and torch.compile, the substrate most pretraining frameworks build on. | 106200 |

### B. Kernels, precision & data tooling

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| FlashAttention | https://github.com/Dao-AILab/flash-attention | Kernel | IO-aware exact attention kernels for CUDA plus the reference implementation of the FlashAttention papers. | 25461 |
| Liger-Kernel | https://github.com/linkedin/Liger-Kernel | Kernel | Triton kernels (fused RMSNorm, RoPE, cross-entropy and more) that cut LLM training memory and raise throughput. | 6738 |
| Transformer Engine | https://github.com/NVIDIA/TransformerEngine | Library | NVIDIA's FP8/FP4 training library and kernels for transformer layers on Hopper, Blackwell and newer GPUs. | 3641 |
| Apex | https://github.com/NVIDIA/apex | Library | NVIDIA's PyTorch extension with fused mixed-precision optimizers and distributed helpers. | 9019 |
| DeepGEMM | https://github.com/deepseek-ai/DeepGEMM | Kernel | DeepSeek's FP8 GEMM library with fine-grained scaling for dense and MoE training and inference. | 9291 |
| FlashMLA | https://github.com/deepseek-ai/FlashMLA | Kernel | DeepSeek's optimized Multi-head Latent Attention (MLA) kernels for Hopper GPUs. | 13379 |
| DeepEP | https://github.com/deepseek-ai/DeepEP | Kernel | Expert-parallel communication library for MoE all-to-all dispatch and combine. | 10533 |
| CUTLASS | https://github.com/NVIDIA/cutlass | Kernel | NVIDIA's CUDA C++ template library for high-performance GEMM and fused kernels; basis of many training kernels. | 10849 |
| Triton | https://github.com/triton-lang/triton | Kernel | Open-source language and compiler for writing GPU/accelerator kernels in Python. | 20786 |
| bitsandbytes | https://github.com/bitsandbytes-foundation/bitsandbytes | Library | Quantization and low-bit optimizer primitives (8-bit Adam, LLM.int8(), NF4) for PyTorch. | 8576 |
| torchao | https://github.com/pytorch/ao | Library | PyTorch-native quantization and low-precision (FP8, MXFP8, NVFP4) training and inference components. | 3050 |
| datatrove | https://github.com/huggingface/datatrove | Library | Hugging Face's large-scale data processing library for filtering, deduplicating and tokenizing pretraining corpora (the FineWeb pipeline). | 3469 |
| Dolma | https://github.com/allenai/dolma | Tool | AllenAI's data curation toolkit and open pretraining corpora (Dolma, Dolmino) used for OLMo. | 1573 |
| NeMo Curator | https://github.com/NVIDIA-NeMo/Curator | Tool | NVIDIA's GPU-accelerated data curation pipeline for deduplication, filtering and synthetic data generation. | 1902 |
| Data-Juicer | https://github.com/datajuicer/data-juicer | Tool | Alibaba's one-stop LLM data preprocessing suite with 100+ operators for quality filtering, dedup and mixture. | 7342 |
| Tokenizers | https://github.com/huggingface/tokenizers | Library | Hugging Face's fast Rust-backed tokenizer library (BPE, Unigram, WordPiece) with training support. | 11444 |
| tiktoken | https://github.com/openai/tiktoken | Library | OpenAI's fast BPE tokenizer library used for GPT-family models. | 19876 |
| SentencePiece | https://github.com/google/sentencepiece | Library | Google's language-independent subword tokenizer (unigram and BPE) used by Llama, T5 and Gemma. | 12218 |
| FineWeb-2 | https://github.com/huggingface/fineweb-2 | Dataset | Code and pipeline for FineWeb-2, Hugging Face's large multilingual web pretraining dataset (FineWeb family). | 276 |
| DCLM (DataComp-LM) | https://github.com/mlfoundations/dclm | Dataset | DataComp-LM: open 240T-token raw pool, 4T-token baseline dataset and baselines for data-centric pretraining research. | 1489 |
| RedPajama-Data | https://github.com/togethercomputer/RedPajama-Data | Dataset | Together's open 1.2T-token pretraining dataset and data processing scripts (RedPajama v1/v2). | 4996 |
| DoReMi | https://github.com/sangmichaelxie/doremi | Tool | Reference implementation of DoReMi domain reweighting for data mixture optimization. | 363 |
| Megatron-Energon | https://github.com/NVIDIA/Megatron-Energon | Tool | Megatron's multi-modal data loader for BLEND mixtures, index mapping and dataset blending at scale. | 397 |

### C. Recipes & training scripts

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| Llama Cookbook | https://github.com/meta-llama/llama-cookbook | Recipe | Meta's official Llama recipes (formerly llama-recipes) for training, finetuning and inference. | 18617 |
| Llama Models | https://github.com/meta-llama/llama-models | Recipe | Model cards, prompts and reference code for the Llama 2/3/4 and Llama Guard families. | 7745 |
| DeepSeek-V3 | https://github.com/deepseek-ai/DeepSeek-V3 | Recipe | Official repo for the 671B MoE DeepSeek-V3 (MLA, DeepSeekMoE, FP8 training) with model code and weights. | 105052 |
| DeepSeek-V3.2-Exp | https://github.com/deepseek-ai/DeepSeek-V3.2-Exp | Recipe | Release repo for V3.2-Exp introducing DeepSeek Sparse Attention with custom kernels and model code. | 1687 |
| Qwen3 | https://github.com/QwenLM/Qwen3 | Recipe | Official Qwen3 repo (also the resolved home of Qwen2.5): dense and MoE models 0.6B–235B with tooling. | 27824 |
| Qwen3.8 | https://github.com/QwenLM/Qwen3.8 | Recipe | Official repo for the 2026 Qwen3.8 model series with model cards, code and deployment tooling. | 4560 |
| OLMo | https://github.com/allenai/OLMo | Recipe | Ai2's fully open OLMo model series: model code, training checkpoints, data and evaluation for OLMo 1/2/3. | 6781 |
| Gemma (JAX) | https://github.com/google-deepmind/gemma | Library | Google DeepMind's JAX/Flax library for Gemma models, including fine-tuning and sampling code. | 5951 |
| NVIDIA Nemotron | https://github.com/NVIDIA-NeMo/Nemotron | Recipe | NVIDIA's open Nemotron model recipes, training code and cookbooks (including Nemotron-H hybrid models). | 2717 |
| PhiCookBook | https://github.com/microsoft/PhiCookBook | Recipe | Microsoft's official cookbook of Phi-3/Phi-4 usage, fine-tuning and evaluation recipes. | 3913 |
| Kimi K2 | https://github.com/MoonshotAI/Kimi-K2 | Recipe | Moonshot's Kimi K2 repo: 1T-parameter MoE, MuonClip training report, model files and inference code. | 11119 |
| Kimi K3 | https://github.com/MoonshotAI/Kimi-K3 | Recipe | Moonshot's 2026 Kimi K3 repo: 2.8T MoE with Kimi Delta Attention, technical report and model/deployment code. | 9204 |
| GLM-4.5 | https://github.com/zai-org/GLM-4.5 | Recipe | Z.ai's GLM-4.5 repo (355B MoE agentic/reasoning/coding models) with technical report and tooling. | 4433 |
| MiniMax-01 | https://github.com/MiniMax-AI/MiniMax-01 | Recipe | MiniMax's MiniMax-01 repo: lightning-attention hybrid models, technical report and inference code. | 3475 |
| Grok-1 | https://github.com/xai-org/grok-1 | Recipe | xAI's open-weights release of Grok-1 (314B MoE) with JAX model code and weights. | 52265 |
| modded-nanogpt | https://github.com/KellerJordan/modded-nanogpt | Recipe | Community speedrun of GPT-2-style pretraining in NanoGPT applying frontier tricks (Muon, RoPE, FP8 and more). | 6108 |
| nanoGPT | https://github.com/karpathy/nanoGPT | Recipe | Karpathy's minimal reference implementation for training and finetuning GPT-style models. | 65747 |
| nanochat | https://github.com/karpathy/nanochat | Recipe | Karpathy's full-stack LLM speedrun from tokenizer and pretraining through finetuning and inference. | 61432 |
| llm.c | https://github.com/karpathy/llm.c | Library | LLM pretraining in raw C/CUDA with minimal dependencies, reproducing GPT-2/GPT-3-style training. | 31752 |
| Marin | https://github.com/marin-community/marin | Framework | Stanford-rooted open lab's end-to-end pretraining stack (Levanter-based) for data, training and evaluation at scale. | 4277 |

### D. Frontier-lab repos & public reports

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| Llama 3 Herd of Models | https://arxiv.org/abs/2407.21783 | Report | Meta's Llama 3 405B technical report: 15.6T-token BF16 pretraining, FP8, 3D parallelism and post-training. | - |
| DeepSeek-V3 Technical Report | https://arxiv.org/abs/2412.19437 | Report | DeepSeek's 671B MoE (37B active) recipe: MLA, auxiliary-loss-free load balancing and FP8 mixed-precision pretraining. | - |
| DeepSeek-V3.2 | https://arxiv.org/abs/2512.02556 | Report | DeepSeek-V3.2 report covering DeepSeek Sparse Attention and scalable RL for open frontier models. | - |
| DeepSeek-V4 | https://arxiv.org/abs/2606.19348 | Report | DeepSeek-V4-Pro (1.6T/49B) and V4-Flash (284B/13B): CSA/HCA hybrid attention, mHC, Muon, 1M context, 32T+ tokens. | - |
| Qwen3 Technical Report | https://arxiv.org/abs/2505.09388 | Report | Alibaba's Qwen3 dense and MoE models (0.6B–235B) with unified thinking and non-thinking modes. | - |
| OLMo 3 | https://arxiv.org/abs/2512.13961 | Report | Ai2's OLMo 3 technical report covering the fully open data, training and evaluation stack. | - |
| Gemma 3 Technical Report | https://arxiv.org/abs/2503.19786 | Report | Google's Gemma 3 family (1B–27B) with long context and multimodal input. | - |
| Gemma 4 Technical Report | https://arxiv.org/abs/2607.02770 | Report | Google's 2026 Gemma 4 family: dense and MoE models from 2.3B to 31B with native multimodality and thinking mode. | - |
| Nemotron-H | https://arxiv.org/abs/2504.03624 | Report | NVIDIA's hybrid Mamba-Transformer family delivering strong accuracy with far fewer training tokens. | - |
| Phi-4 Technical Report | https://arxiv.org/abs/2412.08905 | Report | Microsoft's Phi-4 14B report on synthetic-data-heavy pretraining and data-centric scaling. | - |
| Kimi K2 | https://arxiv.org/abs/2507.20534 | Report | Moonshot's 1T-parameter MoE trained with the MuonClip optimizer and large-scale agentic data. | - |
| GLM-4.5 | https://arxiv.org/abs/2508.06471 | Report | Z.ai's 355B MoE report on agentic, reasoning and coding foundation models. | - |
| Apertus | https://arxiv.org/abs/2509.14233 | Report | Swiss AI's fully open 8B/70B models trained on 15T compliant multilingual tokens with the Goldfish objective. | - |
| Apple Intelligence Foundation Language Models (2025) | https://arxiv.org/abs/2507.13575 | Report | Apple's on-device 3B and server PT-MoE foundation models, including 2-bit quantization-aware training and Private Cloud Compute. | - |

### E. Benchmarks & evaluation

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| lm-evaluation-harness | https://github.com/EleutherAI/lm-evaluation-harness | Framework | EleutherAI's de facto standard harness for few-shot and zero-shot LLM evaluation across hundreds of tasks. | 14710 |
| lighteval | https://github.com/huggingface/lighteval | Framework | Hugging Face's lightweight multi-backend evaluation suite for LLMs and VLMs. | 2612 |
| OpenCompass | https://github.com/open-compass/opencompass | Framework | Shanghai AI Lab's comprehensive LLM evaluation platform with 100+ datasets and leaderboard integration. | 7708 |
| HELM | https://github.com/stanford-crfm/helm | Framework | Stanford CRFM's Holistic Evaluation of Language Models framework with multi-metric, standardized scenarios. | 2992 |
| OLMES | https://github.com/allenai/olmes | Benchmark | Ai2's open, reproducible LLM evaluation suite used for OLMo and standardized reporting. | 418 |
| Inspect AI | https://github.com/UKGovernmentBEIS/inspect_ai | Framework | UK AI Security Institute's framework for LLM evaluations with tools, agents and reproducible logs. | 3588 |
| EvalPlus | https://github.com/evalplus/evalplus | Benchmark | Rigorous code-generation evaluation (HumanEval+/MBPP+) with augmented test cases. | 1853 |
| lmms-eval | https://github.com/EvolvingLMMs-Lab/lmms-eval | Framework | Unified evaluation toolkit for large multimodal models across text, image, video and audio tasks. | 4534 |

---

## 02 · Post-training, fine-tuning & RL

Trainers and frameworks, PEFT/LoRA and memory tooling, RL and preference optimisation, synthetic data and distillation, SFT/preference datasets, and recipes, reports and papers.

### A. Trainers & frameworks

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| TRL | https://github.com/huggingface/trl | Library | Hugging Face's post-training library: SFT, DPO/KTO/ORPO/CPO, GRPO/PPO/REINFORCE and reward modelling | 20051 |
| Unsloth | https://github.com/unslothai/unsloth | Library | Fast, memory-light fine-tuning and RL (GRPO) for LLMs and diffusion models with custom Triton kernels, GGUF/MLX export | 84748 |
| Axolotl | https://github.com/axolotl-ai-cloud/axolotl | Trainer | YAML-configurable fine-tuning for 100+ models: LoRA/QLoRA, full fine-tune, DPO, KTO, GRPO, multipack | 12805 |
| LLaMA-Factory | https://github.com/hiyouga/LlamaFactory | Trainer | Unified efficient fine-tuning of 100+ LLMs and VLMs (SFT, DPO, PPO, GRPO) with CLI and web UI | 76633 |
| torchtune | https://github.com/meta-pytorch/torchtune | Library | PyTorch-native post-training library with composable recipes (SFT, LoRA, DPO, QAT) and memory management | 5840 |
| DeepSpeed-Chat | https://github.com/deepspeedai/DeepSpeedExamples | Framework | DeepSpeed's RLHF pipeline examples: supervised fine-tuning, reward modelling, RLHF and DPO training | 6836 |
| alignment-handbook | https://github.com/huggingface/alignment-handbook | Recipe | Hugging Face's robust recipes for aligning LMs (Zephyr, SmolLM): SFT, DPO, ORPO, KTO | 5735 |
| open-instruct | https://github.com/allenai/open-instruct | Trainer | AllenAI's post-training codebase behind Tulu 2/3 and OLMo, with SFT, DPO, GRPO and RLVR recipes | 3974 |
| verl | https://github.com/verl-project/verl | Framework | HybridFlow RL post-training framework (GRPO, PPO, DAPO, agentic RL) with FSDP/Megatron and vLLM/SGLang rollouts | 24633 |
| OpenRLHF | https://github.com/OpenRLHF/OpenRLHF | Framework | Ray-based RLHF framework: PPO, GRPO, DAPO, RLOO, REINFORCE++, agentic RL with vLLM and async training | 10230 |
| EasyR1 | https://github.com/hiyouga/EasyR1 | Framework | Efficient, scalable multimodal RL training framework built on verl | 5226 |
| SkyRL | https://github.com/skyrl-project/SkyRL | Framework | Modular full-stack RL library for LLMs and agents (SkyRL-Train, SkyRL-Gym, SkyRL-SQL) | 2632 |
| slime | https://github.com/THUDM/slime | Framework | LLM RL-scaling framework pairing Megatron-LM training with SGLang rollouts, used for GLM reasoning models | 8953 |
| ROLL | https://github.com/alibaba/ROLL | Framework | Alibaba's scalable RL library for LLMs (single-controller, Megatron/vLLM rollouts, agentic RL); repo re-created 2026-12-11 so stars reset | 13 |
| AReaL | https://github.com/areal-project/AReaL | Framework | Fully asynchronous RL training system and bridge for LLM-based agent applications | 5978 |
| NeMo RL | https://github.com/NVIDIA-NeMo/RL | Framework | NVIDIA's scalable toolkit for efficient RL post-training (GRPO, DPO, SFT, Ray + Megatron/vLLM) | 2208 |
| prime-rl | https://github.com/PrimeIntellect-ai/prime-rl | Framework | Prime Intellect's asynchronous agentic RL training at scale (GRPO/RLVR, vLLM + FSDP) | 2333 |
| Miles | https://github.com/radixark/miles | Framework | Enterprise RL framework for LLM/VLM post-training, forked from and co-evolving with slime | 3520 |
| vime | https://github.com/vllm-project/vime | Framework | vLLM-project post-training framework built on vLLM for RL scaling | 518 |
| ART | https://github.com/OpenPipe/ART | Trainer | Agent Reinforcement Trainer: on-the-job GRPO training for multi-step agents | 10954 |
| Agent Lightning | https://github.com/microsoft/agent-lightning | Framework | Microsoft's trainer for RL/optimisation of AI agents (APO, RL, supervised) with almost no code changes | 19123 |

### B. PEFT / LoRA / memory tooling

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| PEFT | https://github.com/huggingface/peft | Library | Parameter-efficient fine-tuning: LoRA, DoRA, LoHa, LoKr, IA3, prefix/prompt tuning, QLoRA and quantised adapters | 22037 |
| bitsandbytes | https://github.com/bitsandbytes-foundation/bitsandbytes | Library | k-bit quantisation (NF4, INT8, FP8) for PyTorch that powers QLoRA and 8-bit optimisers | 8576 |
| Liger-Kernel | https://github.com/linkedin/Liger-Kernel | Library | Fused Triton kernels (cross-entropy, RMSNorm, RoPE, SwiGLU, GRPO loss) that cut memory use and speed up fine-tuning | 6738 |
| QLoRA | https://github.com/artidoro/qlora | Library | Reference implementation of QLoRA: 4-bit NormalFloat LoRA fine-tuning that made 65B training fit on one GPU | 11079 |
| LoRA | https://github.com/microsoft/LoRA | Library | Original loralib implementation of Low-Rank Adaptation | 13975 |
| GaLore | https://github.com/jiaweizzhao/GaLore | Library | Memory-efficient training via gradient low-rank projection (full-rank learning in low memory) | 1716 |
| mergekit | https://github.com/arcee-ai/mergekit | Tool | Model-merging toolkit: SLERP, TIES, DARE, passthrough and evolutionary merge recipes | 7522 |

### C. RL & preference optimization

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| Open R1 | https://github.com/huggingface/open-r1 | Recipe | Fully open reproduction of DeepSeek-R1: SFT data, GRPO RL recipes, evaluation and model checkpoints | 26499 |
| DeepSeek-R1 | https://github.com/deepseek-ai/DeepSeek-R1 | Report | Official DeepSeek-R1 repo: paper plus distilled reasoning models (Qwen/Llama) trained from R1 traces | 92098 |
| DeepSeek-Math | https://github.com/deepseek-ai/DeepSeek-Math | Report | DeepSeekMath paper repo that introduced GRPO for reasoning RL | 3524 |
| TinyZero | https://github.com/Jiayi-Pan/TinyZero | Recipe | Minimal reproduction of R1-Zero: a 1.5B–3B model learns self-verification on Countdown via RL | 13283 |
| PRIME | https://github.com/PRIME-RL/PRIME | Framework | Implicit process-reward RL (PRIME) and open online RL training for reasoning LLMs | 1872 |
| Safe RLHF | https://github.com/PKU-Alignment/safe-rlhf | Framework | Constrained value alignment with reward and cost models plus PPO-Lagrangian safe RLHF | 1630 |
| RLHF-Reward-Modeling | https://github.com/RLHFlow/RLHF-Reward-Modeling | Recipe | Recipes for training reward models for RLHF (Bradley-Terry, preference and generative reward models) | 1549 |
| OAT | https://github.com/sail-sg/oat | Framework | Research-friendly framework for LLM online alignment: RL, preference learning and agentic alignment | 681 |

### D. Synthetic data & distillation tooling

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| distilabel | https://github.com/argilla-io/distilabel | Framework | Framework for synthetic data and AI-feedback pipelines built from verified research methods | 3491 |
| Self-Instruct | https://github.com/yizhongw/self-instruct | Tool | Bootstrap instruction data from a small seed set by prompting the model to generate its own instructions | 4613 |
| Magpie | https://github.com/magpie-align/magpie | Tool | Alignment-data synthesis from scratch by prompting aligned LLMs with only their chat template | 906 |
| Cosmopedia | https://github.com/huggingface/cosmopedia | Dataset | Hugging Face's synthetic textbook/flashcard corpus and generation prompts for SFT of small models | 580 |
| MiniLLM (LMOps) | https://github.com/microsoft/LMOps | Library | Microsoft LMOps repo containing MiniLLM reverse-KL distillation plus prompt/LLM tooling (archived) | 4479 |
| DistiLLM | https://github.com/jongwooko/distillm | Library | Official ICML 2024 DistiLLM implementation: skew-KL and adaptive KL for streamlined LLM knowledge distillation | 269 |
| WizardLM (Evol-Instruct) | https://github.com/nlpxucan/WizardLM | Tool | Code and data for Evol-Instruct, which evolved seed instructions into complex WizardLM training data | 9470 |
| NeMo Curator | https://github.com/NVIDIA-NeMo/Curator | Tool | Scalable GPU data-curation toolkit: dedup, quality filtering, classifier scoring, decontamination | 1902 |
| LLM-Decontaminator | https://github.com/lm-sys/llm-decontaminator | Tool | Benchmark-contamination detection that catches rephrased and translated test samples | 326 |

### E. SFT / preference datasets

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| Alpaca | https://huggingface.co/datasets/tatsu-lab/alpaca | Dataset | 52K GPT-3 self-instructed instruction-following demonstrations used to train Stanford Alpaca | - |
| OASST1 | https://huggingface.co/datasets/OpenAssistant/oasst1 | Dataset | OpenAssistant Conversations: 161K human-written, multilingual assistant message trees (CC-BY-SA 4.0) | - |
| UltraChat 200k | https://huggingface.co/datasets/HuggingFaceH4/ultrachat_200k | Dataset | 200K multi-turn synthetic ChatGPT-style dialogues for SFT, split from UltraChat | - |
| OpenHermes-2.5 | https://huggingface.co/datasets/teknium/OpenHermes-2.5 | Dataset | ~1M mostly synthetic instruction and chat samples (GPT-4, code, math) assembled by Teknium | - |
| OpenOrca | https://huggingface.co/datasets/Open-Orca/OpenOrca | Dataset | ~4M augmented FLAN-style GPT-4/GPT-3.5 reasoning traces for instruction tuning | - |
| Tulu 3 SFT Mixture | https://huggingface.co/datasets/allenai/tulu-3-sft-mixture | Dataset | ~939K-sample open SFT mix spanning math, code, chat, safety and instruction following | - |
| SmolTalk | https://huggingface.co/datasets/HuggingFaceTB/smoltalk | Dataset | ~1M SmolLM2 instruction mix (Magpie, Cosmopedia, OpenHermes, systemchat); successor smoltalk2 also public | - |
| LIMA | https://huggingface.co/datasets/GAIR/lima | Dataset | 1,000 curated human instruction/response pairs showing a little high-quality data goes far (gated, auto-approved) | - |
| WizardLM Evol-Instruct 70k | https://huggingface.co/datasets/WizardLM/WizardLM_evol_instruct_70k | Dataset | 70K evolved instructions generated with Evol-Instruct for WizardLM-style fine-tuning | - |
| Magpie-Qwen2-Pro-300K-Filtered | https://huggingface.co/datasets/Magpie-Align/Magpie-Qwen2-Pro-300K-Filtered | Dataset | 300K self-synthesised instructions from Qwen2-Pro (32B) with difficulty filtering | - |
| Magpie-Reasoning-V2-250K-CoT | https://huggingface.co/datasets/Magpie-Align/Magpie-Reasoning-V2-250K-CoT-Deepseek-R1-Llama-70B | Dataset | 250K reasoning traces distilled from DeepSeek-R1 via the Magpie pipeline | - |
| Dolci-Instruct-SFT | https://huggingface.co/datasets/allenai/Dolci-Instruct-SFT | Dataset | Olmo 3 post-training SFT data (Tulu 3 mixture plus Olmo 3 collected prompts) | - |
| OpenR1-Math-220k | https://huggingface.co/datasets/open-r1/OpenR1-Math-220k | Dataset | 220K R1-generated reasoning traces from NuminaMath with correctness filtering | - |
| Bespoke-Stratos-17k | https://huggingface.co/datasets/bespokelabs/Bespoke-Stratos-17k | Dataset | 17K reasoning samples (problems, traces, solutions) released by Bespoke Labs | - |
| UltraFeedback | https://huggingface.co/datasets/openbmb/UltraFeedback | Dataset | ~64K prompts with 4-model responses and GPT-4 fine-grained scalar/verbal feedback | - |
| HH-RLHF | https://huggingface.co/datasets/Anthropic/hh-rlhf | Dataset | Anthropic's helpful and harmless human preference comparisons | - |
| Nectar | https://huggingface.co/datasets/berkeley-nest/Nectar | Dataset | 183K prompts with 7 GPT-4 responses each, ranked by GPT-4 (used for Starling/Nectar reward models) | - |
| PKU-SafeRLHF | https://huggingface.co/datasets/PKU-Alignment/PKU-SafeRLHF | Dataset | ~73K dual preference pairs annotated for both helpfulness and harmlessness | - |
| HelpSteer2 | https://huggingface.co/datasets/nvidia/HelpSteer2 | Dataset | 21K response pairs with five fine-grained quality-attribute ratings for reward modelling | - |
| PRM800K | https://github.com/openai/prm800k | Dataset | 800K step-level human correctness labels for process reward models (MIT; archived repo) | 2151 |
| Math-Shepherd | https://huggingface.co/datasets/peiyi9979/Math-Shepherd | Dataset | Automatically constructed process-supervision data for step-by-step math verifiers | - |

### F. Recipes, tech reports & papers

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| InstructGPT (Training LMs to follow instructions with human feedback) | https://arxiv.org/abs/2203.02155 | Paper | The canonical RLHF pipeline: SFT, reward model from human comparisons, PPO fine-tuning | - |
| PPO (Proximal Policy Optimization Algorithms) | https://arxiv.org/abs/1707.06347 | Paper | Clipped surrogate-objective policy-gradient algorithm underlying RLHF and RLVR trainers | - |
| Constitutional AI | https://arxiv.org/abs/2212.08073 | Paper | RLAIF-style alignment from AI feedback using a written constitution instead of human harm labels | - |
| Self-Instruct | https://arxiv.org/abs/2212.10560 | Paper | Method for bootstrapping instruction-following data from a language model's own generations | - |
| LIMA (Less Is More for Alignment) | https://arxiv.org/abs/2305.11206 | Paper | Shows 1K curated examples can align a base model without RL, motivating data-quality-first SFT | - |
| DPO (Direct Preference Optimization) | https://arxiv.org/abs/2305.18290 | Paper | Reference-free preference optimisation with a closed-form classification loss; now a default post-training stage | - |
| KTO (Kahneman-Tversky Optimization) | https://arxiv.org/abs/2402.01306 | Paper | Prospect-theory preference loss that needs only binary desirable/undesirable labels | - |
| ORPO (Monolithic Preference Optimization) | https://arxiv.org/abs/2403.07691 | Paper | Single-stage SFT + odds-ratio preference optimisation without a reference model | - |
| SimPO (Simple Preference Optimization) | https://arxiv.org/abs/2405.14734 | Paper | Reference-free DPO variant using a length-normalised average log-likelihood reward | - |
| GRPO (DeepSeekMath) | https://arxiv.org/abs/2402.03300 | Paper | Group Relative Policy Optimization: critic-free RL with group-normalised advantages, the backbone of R1-style RLVR | - |
| RLAIF vs RLHF | https://arxiv.org/abs/2309.00267 | Paper | Shows AI-generated preference feedback can match or beat human feedback for RLHF | - |
| Self-Rewarding Language Models | https://arxiv.org/abs/2401.10020 | Paper | Iterative DPO where the model acts as its own LLM-as-a-judge reward model | - |
| GKD (On-Policy Distillation of Language Models) | https://arxiv.org/abs/2306.13649 | Paper | Generalised knowledge distillation using student-generated sequences with teacher feedback (on-policy distillation) | - |
| DAPO | https://arxiv.org/abs/2503.14476 | Paper | Open-source large-scale RL system for LLMs: clip-higher, dynamic sampling, token-level loss, overlong reward shaping | - |
| Understanding R1-Zero-Like Training (Dr. GRPO) | https://arxiv.org/abs/2503.20783 | Paper | Diagnostic of GRPO biases (length, std normalisation) and the Dr. GRPO fix with a strong 7B RL baseline | - |
| Zephyr: Direct Distillation of LM Alignment | https://arxiv.org/abs/2310.16944 | Paper | SFT on UltraChat then DPO on UltraFeedback with AI feedback; the recipe popularised by alignment-handbook | - |
| Tulu 3 | https://arxiv.org/abs/2411.15124 | Report | AllenAI's open post-training recipe: SFT, DPO, RLVR and a frontier-matching open model | - |
| OLMo 2 | https://arxiv.org/abs/2501.00656 | Report | Fully open 7B/13B models with documented open post-training data and recipes | - |
| Olmo 3 | https://arxiv.org/abs/2512.13961 | Report | Fully open reasoning models with the Dolci post-training data suite (think SFT, DPO, RL) | - |
| Llama 3 Herd of Models | https://arxiv.org/abs/2407.21783 | Report | Meta's post-training pipeline: SFT on chat data, rejection sampling, DPO and safety training | - |
| Qwen3 Technical Report | https://arxiv.org/abs/2505.09388 | Report | Qwen3 post-training: long-CoT cold-start SFT, reasoning RL, thinking-mode fusion and general RL | - |
| Gemma 3 Technical Report | https://arxiv.org/abs/2503.19786 | Report | Google's open-model post-training with distillation from a larger teacher and RLHF | - |
| Phi-4 Technical Report | https://arxiv.org/abs/2412.08905 | Report | Microsoft's phi-4 recipe emphasising synthetic data, rejection sampling and orchestrating SFT+DPO | - |
| DeepSeek-R1 | https://arxiv.org/abs/2501.12948 | Report | Pure RL (R1-Zero) and multi-stage GRPO post-training that taught reasoning to open models | - |

Stars retrieved from the GitHub API on 2026-12-20; dataset links checked against the Hugging Face API; paper links checked against the arXiv API.

---

## 03 · Small, tool-use & workflow LLMs

Small-language-model training recipes and from-scratch repos, tool-use / function-calling / agent LLM training, datasets and benchmarks, and reports.

### A. SLM training recipes & from-scratch repos

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---:|
| nanoGPT | https://github.com/karpathy/nanoGPT | Recipe | Minimal, fast PyTorch recipe for pretraining and fine-tuning GPT-2-scale models. | 65747 |
| nanochat | https://github.com/karpathy/nanochat | Recipe | Full-stack, $100-budget ChatGPT clone: tokenizer, pretraining, SFT, RL and web UI. | 61432 |
| llm.c | https://github.com/karpathy/llm.c | Recipe | GPT-2/GPT-3-style LLM training in dependency-light C/CUDA, from scratch. | 31752 |
| modded-nanogpt | https://github.com/KellerJordan/modded-nanogpt | Recipe | Speedrun-style NanoGPT (124M) training in about 90 seconds using modern optimizations. | 6108 |
| SmolLM | https://github.com/huggingface/smollm | Recipe | SmolLM / SmolLM2 / SmolLM3 family: pretraining corpora, recipes and checkpoints for 135M-3B models. | 3985 |
| TinyLlama | https://github.com/jzhang38/TinyLlama | Recipe | Open 1.1B Llama pretrained on 3T tokens; canonical small-model pretraining recipe (repo archived). | 8996 |
| MobileLLM | https://github.com/facebookresearch/MobileLLM | Recipe | Meta's sub-billion on-device model family: deep-thin architectures, block-wise weight sharing, training/eval code. | 1474 |
| PhiCookBook | https://github.com/microsoft/PhiCookBook | Recipe | Microsoft's cookbook for Phi and Phi-4-mini SLMs: fine-tuning, RAG, evaluation and deployment. | 3913 |
| BitNet | https://github.com/microsoft/BitNet | Library | Official 1-bit LLM inference stack for BitNet b1.58 / 2B4T; the training recipe is documented in its papers. | 42909 |
| MiniMind | https://github.com/jingyaogong/minimind | Recipe | From-scratch 64M-parameter LLM pretraining + SFT pipeline, runnable in about 2 hours. | 77582 |
| Llama Cookbook | https://github.com/meta-llama/llama-cookbook | Recipe | Meta's official Llama recipes for fine-tuning, inference and end-to-end use cases, including Llama 3.2 1B/3B. | 18617 |
| Qwen3 (incl. Qwen2.5) | https://github.com/QwenLM/Qwen3 | Recipe | Qwen3 repo (Qwen2.5 now redirects here): small 0.6B-4B dense models with run/fine-tune/deploy guides. | 27824 |
| Gemma Cookbook | https://github.com/google-gemma/cookbook | Recipe | Google's Gemma guides and notebooks for fine-tuning and running Gemma small/edge models, incl. Gemma 3n examples. | 4208 |
| LitGPT | https://github.com/Lightning-AI/litgpt | Framework | 20+ high-performance LLM implementations with pretrain, fine-tune and deploy recipes (cross-ref: pretraining lane). | 13794 |
| MiniCPM | https://github.com/OpenBMB/MiniCPM | Recipe | OpenBMB's on-device MiniCPM (through MiniCPM5) small LLM family: training, fine-tuning and inference. | 12185 |

### B. Tool-use / function-calling / agent LLM training

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---:|
| Gorilla | https://github.com/ShishirPatil/gorilla | Recipe | Training/eval code for API-calling LLMs (Gorilla, APIBench) and home of the Berkeley Function Calling Leaderboard. | 13106 |
| xLAM | https://github.com/SalesforceAIResearch/xLAM | Recipe | Salesforce's Large Action Model family (1B-8x22B) with data pipeline for function calling and agent tasks. | 642 |
| AgentTuning | https://github.com/THUDM/AgentTuning | Recipe | AgentInstruct + hybrid instruction tuning that produced AgentLM 7B/13B/70B without losing general ability. | 1507 |
| Hermes Function Calling | https://github.com/NousResearch/Hermes-Function-Calling | Recipe | Nous Research's data format, prompt template, parser and fine-tuning pipeline for Hermes function calling. | 1509 |
| ToolBench (ToolLLM) | https://github.com/OpenBMB/ToolBench | Framework | Platform for training, serving and evaluating tool-learning LLMs on 16k+ real-world APIs (ToolEval). | 5784 |
| ToolAlpaca | https://github.com/tangqiaoyu/ToolAlpaca | Recipe | Multi-agent simulated tool-use corpus (3.9k cases, 400+ APIs) for fine-tuning compact 7B/13B models. | 879 |
| ToolGen | https://github.com/Reason-Wang/ToolGen | Recipe | ICLR 2025 code for unifying tool retrieval and tool calling as language-model generation. | 186 |
| Tool-N1 | https://github.com/NVlabs/Tool-N1 | Recipe | Nemotron-Research-Tool-N1: R1-style RL (GRPO) for tool-using reasoning models, including pure-RL findings. | 232 |
| ToolRL | https://github.com/qiancheng0/ToolRL | Recipe | NeurIPS 2025 study of reward design for tool selection and application, trained with GRPO. | 537 |
| WebRL | https://github.com/THUDM/WebRL | Recipe | Self-evolving online curriculum RL (outcome reward model + adaptive KL) for open-LLM web agents. | 539 |
| AgentGym | https://github.com/WooooDyy/AgentGym | Framework | Multi-environment agent exploration platform with trajectory data, benchmarks and the AgentEvol method. | 863 |
| AgentGym-RL | https://github.com/WooooDyy/AgentGym-RL | Framework | Multi-turn RL framework for training LLM agents on long-horizon decision-making tasks. | 900 |
| Agent Lightning | https://github.com/microsoft/agent-lightning | Framework | Microsoft's trainer for turning existing AI agents into trainable agents (RL/SFT and related methods). | 19123 |
| OpenPipe ART | https://github.com/OpenPipe/ART | Framework | Agent Reinforcement Trainer: GRPO-based on-the-job training for multi-step agents and tool workflows. | 10954 |
| TinyZero | https://github.com/Jiayi-Pan/TinyZero | Recipe | Minimal reproduction of DeepSeek R1-Zero: RL from small Qwen2.5 base models with verifiable countdown rewards. | 13283 |
| open-r1 | https://github.com/huggingface/open-r1 | Recipe | Fully open DeepSeek-R1 reproduction: data generation, RL recipes, evaluation and small distilled models. | 26499 |
| LIMO | https://github.com/GAIR-NLP/LIMO | Recipe | COLM 2025 "Less is More for Reasoning": curated minimal examples that elicit strong small-model reasoning. | 1085 |
| s1 | https://github.com/simplescaling/s1 | Recipe | 1K-example reasoning SFT dataset plus inference-time "budget forcing" for test-time scaling. | 6670 |
| Agent0 | https://github.com/aiming-lab/Agent0 | Recipe | Self-evolving tool-integrated agents trained from zero human-curated data via curriculum/executor co-evolution. | 1298 |
| R-Zero | https://github.com/Chengsong-Huang/R-Zero | Recipe | Self-evolving reasoning LLM: Challenger and Solver co-train from zero external data (ICLR 2026). | 874 |
| OpenThoughts-Agent | https://github.com/open-thoughts/OpenThoughts-Agent | Recipe | 2026 data recipes and datagen/SFT/RL stack, with a public leaderboard, for training small agentic models. | 320 |
| Outlines | https://github.com/dottxt-ai/outlines | Library | Constrained decoding / structured output library; inference-side tooling for enforcing tool-call JSON schemas when serving trained models. | 16063 |

### C. Datasets & benchmarks

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---:|
| tau-bench | https://github.com/sierra-research/tau-bench | Benchmark | Tool-agent-user interaction benchmark for real-world domains, with the pass^k reliability metric. | 1538 |
| tau2-bench | https://github.com/sierra-research/tau2-bench | Benchmark | Successor to tau-bench for tool-agent-user interaction in real-world domains; actively maintained. | 2655 |
| AgentBench | https://github.com/THUDM/AgentBench | Benchmark | Multi-environment benchmark evaluating LLMs as agents (ICLR 2024). | 3861 |
| WebArena | https://github.com/web-arena-x/webarena | Benchmark | Realistic self-hosted web environment for building and evaluating autonomous web agents. | 1658 |
| StableToolBench | https://github.com/THUNLP-MT/StableToolBench | Benchmark | More stable, reproducible tool-learning benchmark built on ToolBench with virtual API servers. | 244 |
| BFCL (Berkeley Function Calling Leaderboard) | https://github.com/ShishirPatil/gorilla/tree/main/berkeley-function-call-leaderboard | Benchmark | Function-calling leaderboard and evaluation harness; lives in the Gorilla repo (star count is for that repo). | 13106 |
| API-Bank | https://github.com/AlibabaResearch/DAMO-ConvAI | Benchmark | Benchmark plus training dialogues for tool-augmented LLMs, in the `api-bank/` folder of DAMO-ConvAI. | 1629 |
| ToolQA | https://github.com/night-chen/ToolQA | Benchmark | Tool-use QA dataset with easy/hard splits across eight real-world scenarios. | 289 |
| TinyStories dataset | https://huggingface.co/datasets/roneneldan/TinyStories | Dataset | Synthetic short stories with simple vocabulary for training and evaluating tiny language models. | - |
| SmolLM corpus | https://huggingface.co/datasets/HuggingFaceTB/smollm-corpus | Dataset | Pretraining corpora behind SmolLM (FineWeb-Edu, Cosmopedia, Python-Edu and related subsets). | - |
| SmolTalk | https://huggingface.co/datasets/HuggingFaceTB/smoltalk | Dataset | SmolLM2's SFT conversation mixture for small instruction-tuned models. | - |
| xLAM Function Calling 60K | https://huggingface.co/datasets/Salesforce/xlam-function-calling-60k | Dataset | 60k verified, executable function-calling examples generated by the APIGen pipeline. | - |
| APIGen-MT-5K | https://huggingface.co/datasets/Salesforce/APIGen-MT-5k | Dataset | Multi-turn function-calling conversations generated by the APIGen-MT simulated agent-human pipeline. | - |

### D. Reports, papers & awesome lists

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---:|
| TinyStories (paper) | https://arxiv.org/abs/2305.07759 | Paper | Shows sub-10M-parameter models can produce coherent English when trained on simple synthetic stories. | - |
| Phi-1: Textbooks Are All You Need | https://arxiv.org/abs/2306.11644 | Paper | 1.3B code model trained on filtered web data plus synthetic "textbook" data; the data-quality recipe. | - |
| Phi-1.5 technical report | https://arxiv.org/abs/2309.05463 | Paper | 1.3B model exploring textbook-quality data for common-sense reasoning and general capability. | - |
| Phi-3 technical report | https://arxiv.org/abs/2404.14219 | Paper | 3.8B phi-3-mini and larger variants trained on heavily filtered web plus synthetic data. | - |
| Phi-4-Mini technical report | https://arxiv.org/abs/2503.01743 | Paper | 3.8B Phi-4-Mini plus multimodal model via mixture-of-LoRAs, built for compact deployment. | - |
| SmolLM2: When Smol Goes Big | https://arxiv.org/abs/2502.02737 | Paper | Data-centric multi-stage pretraining of a 1.7B model on ~11T tokens; introduces FineMath, Stack-Edu, SmolTalk. | - |
| SmolLM3: smol, multilingual, long-context reasoner | https://huggingface.co/blog/smollm3 | Report | Official release report for the 3B SmolLM3: staged pretraining, long context, reasoning modes and tool use. | - |
| MobileLLM (paper) | https://arxiv.org/abs/2402.14905 | Paper | ICML 2024 study of sub-billion on-device LMs: deep-thin design, embedding sharing, GQA and block-wise weight sharing. | - |
| BitNet b1.58: The Era of 1-bit LLMs | https://arxiv.org/abs/2402.17764 | Paper | Ternary {-1, 0, 1} weight LLM training recipe matching FP16 quality at lower cost. | - |
| Gorilla (paper) | https://arxiv.org/abs/2305.15334 | Paper | Retriever-aware fine-tuning of LLaMA for API calls and the APIBench evaluation. | - |
| xLAM (paper) | https://arxiv.org/abs/2409.03215 | Paper | Technical report for Salesforce's 1B-8x22B action-model family and its unified data pipeline. | - |
| APIGen (paper) | https://arxiv.org/abs/2406.18518 | Paper | Automated, three-stage verifiable function-calling data-generation pipeline (60k examples in the released set). | - |
| ToolACE (paper) | https://arxiv.org/abs/2409.00920 | Paper | Self-evolution synthesis of diverse, verified tool-calling data plus a dual-layer validation method. | - |
| AgentTuning (paper) | https://arxiv.org/abs/2310.12823 | Paper | AgentInstruct trajectories mixed with general instructions to build AgentLM while preserving general abilities. | - |
| LIMO: Less is More for Reasoning | https://arxiv.org/abs/2502.03387 | Paper | COLM 2025 result that ~800 carefully designed reasoning examples can activate complex reasoning in small models. | - |
| Small Language Models are the Future of Agentic AI | https://arxiv.org/abs/2506.02153 | Paper | NVIDIA position paper arguing specialized SLMs are better suited and more economical for most agent invocations. | - |
| Small Language Models: Survey, Measurements, and Insights | https://arxiv.org/abs/2409.15790 | Paper | Surveys 70 open SLMs (100M-5B), comparing architectures, training data, algorithms and on-device costs. | - |
| Awesome Small Language Models | https://github.com/slashml/awesome-small-language-models | List | Curated list of small language model releases, papers and resources. | 142 |
| Awesome LLM JSON | https://github.com/imaurer/awesome-llm-json | List | Resources for JSON generation, function calling, tools and constrained decoding with LLMs. | 2168 |
| Awesome Function Callings | https://github.com/Applied-Machine-Learning-Lab/Awesome-Function-Callings | List | Curated papers and resources on function calling in LLMs. | 71 |

---

## 04 · Audio, voice & speech

ASR and speech training toolkits, speech/audio LLMs, TTS, voice cloning and music/audio generation, audio encoders, datasets and reports.

### A. ASR & speech training toolkits

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---:|
| NVIDIA NeMo (Speech) | https://github.com/NVIDIA-NeMo/Speech | Framework | End-to-end speech toolkit: ASR (Parakeet, Canary), TTS, speaker diarization and speech-LLM training recipes on PyTorch Lightning. | 18852 |
| ESPnet | https://github.com/espnet/espnet | Framework | End-to-end speech processing toolkit with reproducible recipes for ASR, TTS, speech translation, SSL and spoken language understanding. | 10037 |
| icefall | https://github.com/k2-fsa/icefall | Recipe | Next-generation Kaldi recipes on k2 + PyTorch: Zipformer, Conformer, transducer/CTC and Whisper fine-tuning recipes. | 1544 |
| SpeechBrain | https://github.com/speechbrain/speechbrain | Library | PyTorch speech toolkit with training recipes for ASR, speaker verification, diarization, separation, enhancement and speech LLMs. | 11991 |
| WeNet | https://github.com/wenet-e2e/wenet | Library | Production-oriented E2E ASR with unified streaming/non-streaming U2 models, Paraformer and Whisper recipes plus runtime. | 5261 |
| wav2letter | https://github.com/flashlight/wav2letter | Library | Flashlight's E2E ASR toolkit: convolutional acoustic models, wav2vec-style pretraining, beam-search decoders and recipes. | 6442 |
| Kaldi | https://github.com/kaldi-asr/kaldi | Framework | Classic C++ ASR toolkit (HMM-GMM/DNN, chain models, lattice-free MMI) that defined reproducible speech recipes. | 15520 |
| Hugging Face Transformers | https://github.com/huggingface/transformers | Library | Reference PyTorch implementations and training examples for Whisper, Wav2Vec2, Parakeet, AST, MusicGen and other audio models. | 170046 |
| OpenAI Whisper | https://github.com/openai/whisper | Library | Official Whisper model code and weights; upstream repo is inference-only, with fine-tuning done via Transformers, NeMo, icefall or community repos. | 115187 |
| Distil-Whisper | https://github.com/huggingface/distil-whisper | Recipe | Knowledge-distillation training code and recipes for smaller, faster Whisper students (distil-large-v3, distil-small.en, ...). | 4115 |
| Whisper-Finetune | https://github.com/yeyupiaoling/Whisper-Finetune | Recipe | Community Whisper fine-tuning repo: train with or without timestamp labels, plus accelerated inference and Web/Windows/Android deployment. | 1221 |
| FunASR | https://github.com/modelscope/FunASR | Library | ModelScope's speech toolkit: Paraformer, SenseVoice, FSMN-VAD and punctuation models with training/fine-tuning recipes and a large pretrained model zoo. | 21347 |
| PaddleSpeech | https://github.com/PaddlePaddle/PaddleSpeech | Framework | Baidu PaddlePaddle speech toolkit covering ASR, TTS, speaker verification, keyword spotting and streaming deployment. | 12703 |
| pyannote.audio | https://github.com/pyannote/pyannote-audio | Library | PyTorch toolkit for speaker diarization, segmentation and voice activity detection with training pipelines and pretrained models. | 10923 |

### B. Speech/audio LLMs

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---:|
| Qwen2-Audio | https://github.com/QwenLM/Qwen2-Audio | Library | Qwen audio-language model (audio QA, captioning, dialogue) with weights and inference/demo/eval code; no trainer in repo. | 2107 |
| Qwen2.5-Omni | https://github.com/QwenLM/Qwen2.5-Omni | Library | Any-to-any omni model (text/audio/image/video understanding; streaming speech + text generation) with weights, inference code and cookbooks; no trainer in repo. | 4110 |
| Qwen3-Omni | https://github.com/QwenLM/Qwen3-Omni | Library | Qwen3-Omni omni-modal model (audio understanding + speech generation via Thinker-Talker) with weights, demos and cookbooks; no trainer in repo. | 4141 |
| Qwen3-ASR | https://github.com/QwenLM/Qwen3-ASR | Library | Qwen3-ASR multilingual speech-recognition models with inference code and an official SFT fine-tuning script (`finetuning/qwen3_asr_sft.py`). | 4054 |
| SALMONN | https://github.com/bytedance/SALMONN | Library | ByteDance's SALMONN audio-language model (generic hearing for LLMs via Whisper + BEATs encoders); repo holds model info/resources, training described in paper. | 1588 |
| Ultravox | https://github.com/fixie-ai/ultravox | Library | Open-weight speech LLM (Llama/Qwen backbones + audio encoder) with full training code (`ultravox/training/train.py`), tools and recipes. | 4593 |
| Moshi | https://github.com/kyutai-labs/moshi | Library | Kyutai's full-duplex speech-text dialogue foundation model (Mimi codec + Helium LM, inner monologue); weights, configs and streaming inference code, no trainer in repo. | 11727 |
| Mini-Omni | https://github.com/gpt-omni/mini-omni | Library | Any-to-any streaming speech LLM (listen while thinking, talk while thinking) with weights and inference/web server code; Mini-Omni2 lives in gpt-omni/mini-omni2. | 3583 |
| Step-Audio2 | https://github.com/stepfun-ai/Step-Audio2 | Library | StepFun's end-to-end audio LLM for audio understanding and speech conversation, with inference code, vLLM serving and weights; no trainer in repo. | 1531 |
| GLM-4-Voice | https://github.com/zai-org/GLM-4-Voice | Library | Zhipu's end-to-end speech chatbot (GLM-4-9B + speech tokenizer + CosyVoice decoder) with inference code and bundled CosyVoice training scripts. | 3247 |
| Freeze-Omni | https://github.com/VITA-MLLM/Freeze-Omni | Library | Low-latency speech-to-speech dialogue model with a frozen LLM and speech encoder/adapter; weights and inference code, two-stage training described in paper. | 407 |
| Audio Flamingo | https://github.com/NVIDIA/audio-flamingo | Library | NVIDIA's open audio-language model family (Audio Flamingo / Flamingo 2) for audio understanding, captioning and dialogue; repo hosts model info/checkpoints, training described in papers. | 1237 |

### C. TTS, voice cloning & music/audio generation

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---:|
| Coqui TTS (Idiap fork) | https://github.com/idiap/coqui-ai-TTS | Library | Maintained fork of Coqui TTS (original coqui-ai/TTS: 46,349 stars, inactive since 2024): training scripts for VITS, YourTTS, XTTS-v2 fine-tuning and vocoders. | 2362 |
| Piper | https://github.com/OHF-Voice/piper1-gpl | Library | Fast local neural TTS (VITS-based) with a real training pipeline (`src/piper_tts/train`, docs/TRAINING.md); GPL successor to archived rhasspy/piper (11,349 stars). | 6700 |
| VITS | https://github.com/jaywalnut310/vits | Recipe | Original VITS end-to-end TTS training code (conditional VAE + adversarial learning + monotonic alignment search) with multi-speaker training scripts. | 7895 |
| StyleTTS2 | https://github.com/yl4579/StyleTTS2 | Recipe | StyleTTS 2 training code (style diffusion + adversarial training with a speech language model) and pretrained checkpoints. | 6395 |
| F5-TTS | https://github.com/SWivid/F5-TTS | Recipe | Flow-matching zero-shot TTS with full training and fine-tuning CLI/Gradio (`src/f5_tts/train`) plus pretrained models. | 15783 |
| Fish Speech | https://github.com/fishaudio/fish-speech | Library | Fish Audio's open multilingual TTS/voice-cloning model family with weights, inference API and WebUI; no trainer in the current repo tree. | 34246 |
| CosyVoice | https://github.com/QwenAudio/CosyVoice | Framework | Alibaba's multilingual zero-shot TTS family (CosyVoice, CosyVoice 2, CosyVoice 3) with training scripts (`cosyvoice/bin/train.py`) and inference pipelines. | 24801 |
| GPT-SoVITS | https://github.com/bilibili/GPT-SoVITS | Framework | Few-shot voice-cloning TTS (SoVITS + GPT) with training scripts (`s1_train.py`, `s2_train.py`), WebUI and 1-minute fine-tuning data recipe. | 64735 |
| RVC WebUI | https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI | Framework | Retrieval-based voice conversion (RVC) training + inference WebUI: HuBERT features, retrieval index and pretrained base models. | 39712 |
| so-vits-svc | https://github.com/svc-develop-team/so-vits-svc | Framework | SoftVC VITS singing voice conversion toolkit with training/inference code and pretrained models (archived, last push 2023). | 27992 |
| Chatterbox | https://github.com/resemble-ai/chatterbox | Library | Resemble AI's open TTS/voice-conversion family (Chatterbox, Multilingual, Turbo) with weights and inference examples; no trainer in repo. | 29008 |
| Orpheus-TTS | https://github.com/canopyai/Orpheus-TTS | Recipe | Llama-based expressive TTS with pretraining (`pretrain/train.py`) and fine-tuning (`finetune/train.py`) scripts plus model weights. | 6440 |
| Amphion | https://github.com/open-mmlab/Amphion | Framework | Audio generation toolkit with training recipes for TTS (VITS, MaskGCT, ...), singing voice synthesis, voice conversion, text-to-audio and neural codecs (`bins/tts/train.py` etc.). | 10366 |
| IndexTTS | https://github.com/index-tts/index-tts | Library | Bilibili's industrial zero-shot TTS system (IndexTTS / IndexTTS-2) with zero-shot voice cloning and emotion/duration control; checkpoints, inference code and training utilities. | 25615 |
| Higgs Audio | https://github.com/boson-ai/higgs-audio | Library | Boson AI's audio LLM (Higgs Audio V2) for expressive TTS and audio understanding: code, weights and examples. | 8422 |
| Zonos | https://github.com/Zyphra/Zonos | Library | Zyphra's open TTS with speaker embedding, emotion and natural-language voice conditioning; weights and inference code, no trainer in repo. | 7255 |
| Bark | https://github.com/suno-ai/bark | Library | Suno's text-to-audio model generating speech, laughter, music and sound effects with speaker prompts; weights and inference code only, no trainer in repo. | 39415 |
| AudioCraft | https://github.com/facebookresearch/audiocraft | Framework | Meta's audio generation codebase: MusicGen, AudioGen, MAGNeT and EnCodec, with a training entry point (`audiocraft/train.py`) and docs/TRAINING.md. | 24068 |
| Stable Audio Tools | https://github.com/Stability-AI/stable-audio-tools | Framework | Training and inference toolkit for Stable Audio Open and Stable Codec: text-to-audio diffusion/transformer models with `train.py`. | 3939 |
| ACE-Step | https://github.com/ACE-Music/ACE-Step | Framework | Open music-generation foundation model (lyrics-to-song, full-length tracks) with trainer (`trainer.py`), inference pipelines and checkpoints. | 5269 |
| YuE | https://github.com/multimodal-art-projection/YuE | Library | Open foundation model for long-form music generation (lyrics-to-song, full songs) with weights and inference code; trainer not included in repo. | 14097 |
| DiffRhythm | https://github.com/ASLP-lab/DiffRhythm | Framework | Latent-diffusion full-length song generation (DiffRhythm) with training scripts (`train/train.py`, `scripts/train.sh`) and checkpoints. | 2397 |

### D. Audio encoders & front-ends

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---:|
| microsoft/unilm (BEATs, WavLM) | https://github.com/microsoft/unilm | Library | Microsoft's unified-LM monorepo hosting BEATs (audio SSL), WavLM (speech SSL) and other speech/audio pre-training code and checkpoints. | 22254 |
| fairseq | https://github.com/facebookresearch/fairseq | Framework | Meta's archived sequence-modeling toolkit: wav2vec 2.0, HuBERT, MMS and textless-NLP training code and recipes. | 32197 |
| AudioMAE | https://github.com/facebookresearch/AudioMAE | Library | Masked autoencoder pre-training for audio spectrograms (Audio-MAE) with training/eval code and checkpoints (archived). | 673 |
| AST | https://github.com/YuanGongND/ast | Library | Audio Spectrogram Transformer training and evaluation code for audio classification (AudioSet, ESC-50) with checkpoints. | 1486 |
| s3prl | https://github.com/s3prl/s3prl | Framework | Self-supervised speech representation learning toolkit: upstream pre-training and downstream benchmarking across many SSL models. | 2573 |
| Silero VAD | https://github.com/snakers4/silero-vad | Library | Lightweight enterprise-grade voice activity detector (ONNX/PyTorch) used as front-end preprocessing for speech pipelines. | 10937 |
| LAION-CLAP | https://github.com/LAION-AI/CLAP | Library | Contrastive Language-Audio Pretraining (CLAP / larger_clap) reference code, checkpoints and audio-text embedding tools. | 2384 |
| EnCodec | https://github.com/facebookresearch/encodec | Library | Neural audio codec (streaming SEANet + residual vector quantization) reference code and checkpoints; tokenizer behind MusicGen/AudioCraft. | 4076 |

### E. Datasets

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---:|
| LibriSpeech | https://www.openslr.org/12/ | Dataset | 960 h of read English speech from LibriVox audiobooks; standard ASR benchmark (clean/other splits). | - |
| LibriTTS | https://www.openslr.org/60/ | Dataset | 585 h multi-speaker English TTS corpus at 24 kHz with aligned text, derived from LibriSpeech. | - |
| Common Voice | https://github.com/common-voice/common-voice | Dataset | Mozilla's community-collected multilingual speech corpus (100+ languages) with validation and release tooling. | 3510 |
| GigaSpeech | https://github.com/SpeechColab/GigaSpeech | Dataset | 10,000 h multi-domain English ASR corpus from audiobooks, podcasts and YouTube with dev/test sets. | 738 |
| MLS | https://www.openslr.org/94/ | Dataset | Multilingual LibriSpeech: LibriVox read speech in 8 languages (English alone ~44.7k h); standard multilingual ASR benchmark. | - |
| WenetSpeech | https://github.com/wenet-e2e/WenetSpeech | Dataset | 10,000+ h Chinese ASR corpus mined from YouTube and podcasts with transcriptions and rich metadata. | 649 |
| Emilia | https://huggingface.co/datasets/amphion/Emilia-Dataset | Dataset | Large-scale multilingual in-the-wild speech generation dataset (Emilia, 100k+ h) for TTS and speech LLMs. | - |
| AudioSet | https://research.google.com/audioset/ | Dataset | Ontology and 2M+ 10-second YouTube clips annotated with 527 audio event classes; standard audio tagging and SSL benchmark. | - |
| AudioCaps | https://audiocaps.github.io/ | Dataset | About 46k audio clips with human-written captions (sourced from AudioSet); standard audio captioning and audio-language benchmark. | - |
| LJ Speech | https://keithito.com/LJ-Speech-Dataset/ | Dataset | 13,100 short English clips (~24 h) from a single LibriVox reader; classic single-speaker TTS dataset. | - |
| MusicCaps | https://huggingface.co/datasets/google/musiccaps | Dataset | 5.5k music clips with expert text captions (from AudioSet music), the standard text-to-music evaluation set. | - |

### F. Reports, papers & lists

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---:|
| Whisper | https://arxiv.org/abs/2212.04356 | Paper | Robust Speech Recognition via Large-Scale Weak Supervision: 680k h weakly supervised multitask ASR/translation model. | - |
| wav2vec 2.0 | https://arxiv.org/abs/2006.11477 | Paper | Self-supervised contrastive pretraining over quantized speech latents; foundation for low-resource ASR. | - |
| HuBERT | https://arxiv.org/abs/2106.07447 | Paper | Hidden-unit BERT: masked prediction over offline-clustered speech units for self-supervised speech representation learning. | - |
| AudioLM | https://arxiv.org/abs/2209.03143 | Paper | Language-modeling approach to audio generation with semantic and acoustic tokens; precursor to MusicLM, Moshi and speech LLMs. | - |
| MusicLM | https://arxiv.org/abs/2301.11325 | Paper | Hierarchical sequence-to-sequence text-to-music generation (MuLan + w2v-BERT + SoundStream). | - |
| AudioCraft | https://arxiv.org/abs/2306.05284 | Paper | Simple and Controllable Music Generation: MusicGen single-stage LM over EnCodec RVQ tokens, plus AudioGen. | - |
| Moshi | https://arxiv.org/abs/2410.00037 | Paper | Speech-text foundation model for real-time full-duplex dialogue with Mimi codec, inner monologue and TTS. | - |
| Qwen2-Audio | https://arxiv.org/abs/2407.10759 | Paper | Qwen2-Audio technical report: audio-language pretraining and instruction tuning for audio understanding, captioning and dialogue. | - |
| SALMONN | https://arxiv.org/abs/2310.13289 | Paper | SALMONN: generic hearing abilities for LLMs via Whisper + BEATs encoders and a window-level Q-Former. | - |
| VALL-E | https://arxiv.org/abs/2301.02111 | Paper | Neural codec language model for zero-shot TTS from 3-second prompts; launched the codec-LM TTS line. | - |
| CosyVoice | https://arxiv.org/abs/2407.05407 | Paper | Scalable multilingual zero-shot TTS with supervised semantic speech tokens, flow matching and vocoder. | - |
| F5-TTS | https://arxiv.org/abs/2410.06885 | Paper | Flow-matching zero-shot TTS with DiT decoder and ConvNeXt text encoder; non-autoregressive, no phoneme aligner. | - |
| Recent Advances in Speech Language Models: A Survey | https://arxiv.org/abs/2410.03751 | Paper | ACL 2025 survey of speech language models: architectures, training data, evaluation and open challenges. | - |
| awesome-speech-recognition-speech-synthesis-papers | https://github.com/zzw922cn/awesome-speech-recognition-speech-synthesis-papers | List | Long-running paper list covering ASR, speaker verification, TTS, singing voice synthesis and voice conversion. | 3132 |
| awesome-whisper | https://github.com/sindresorhus/awesome-whisper | List | Awesome list for the Whisper ecosystem: ports, fine-tunes, tooling and deployments. | 2443 |
| speech-trident | https://github.com/ga642381/speech-trident | List | Awesome speech/audio LLMs, speech representation learning and neural codec models. | 1248 |
| awesome-large-audio-models | https://github.com/EmulationAI/awesome-large-audio-models | List | Collection of resources on large language models applied to audio AI. | 748 |
| Awesome-SpeechLM-Survey | https://github.com/dreamtheater123/Awesome-SpeechLM-Survey | List | Paper list and companion repo for the ACL 2025 survey on speech language models. | 227 |

---

## 05 · Vision, image & video

Image generation and diffusion/flow-matching training, vision-language (VLM) training, video and world-model training, datasets and reports.

### A. Image generation & diffusion training

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| diffusers | https://github.com/huggingface/diffusers | Library | Hugging Face library with official training scripts/examples for UNet, DiT, SDXL, SD3, Flux, ControlNet and LoRA. | 35145 |
| sd-scripts | https://github.com/kohya-ss/sd-scripts | Library | The de-facto LoRA, DreamBooth and full fine-tuning scripts for SD1.x/2.x, SDXL, SD3 and Flux. | 7310 |
| kohya_ss | https://github.com/bmaltais/kohya_ss | Framework | Gradio GUI that wraps sd-scripts for LoRA/DreamBooth training and dataset preparation. | 12687 |
| OneTrainer | https://github.com/Nerogar/OneTrainer | Framework | Modular GUI/CLI trainer for SD, SDXL and Flux with LoRA, full fine-tuning, masking and LoRA merging. | 3294 |
| SimpleTuner | https://github.com/bghira/SimpleTuner | Framework | Multi-model fine-tuning toolkit (Flux, SD3, SDXL, Sana, PixArt, Kolors) with LoRA/LyCORIS and DeepSpeed. | 2971 |
| musubi-tuner | https://github.com/kohya-ss/musubi-tuner | Library | Training scripts for large DiT models including HunyuanVideo, Wan, FramePack, Flux and SD3.5. | 2159 |
| ai-toolkit | https://github.com/ostris/ai-toolkit | Framework | Ostris's LoRA/fine-tuning toolkit and web UI for Flux, SDXL and other image/video models. | 12906 |
| ControlNet | https://github.com/lllyasviel/ControlNet | Library | Original ControlNet training and inference code for adding spatial conditioning to diffusion models. | 34190 |
| DiT | https://github.com/facebookresearch/DiT | Library | Reference PyTorch Diffusion Transformer training code for class-conditional ImageNet (archived, still the canonical baseline). | 8663 |
| flow_matching | https://github.com/facebookresearch/flow_matching | Library | PyTorch library for continuous and discrete flow matching, guidance and training loops. | 4887 |
| SiT | https://github.com/willisma/SiT | Library | Scalable Interpolant Transformers: flow-matching and diffusion training on ImageNet with interpolant/guidance ablations. | 1234 |
| RectifiedFlow | https://github.com/gnobitab/RectifiedFlow | Library | Official rectified flow code (1-rectified flow, 2-rectified flow, reflow) for fast few-step generation. | 1668 |
| VAR | https://github.com/FoundationVision/VAR | Library | Visual Autoregressive Modeling: next-scale prediction image generation with full training code. | 8783 |
| LlamaGen | https://github.com/FoundationVision/LlamaGen | Library | Autoregressive image generation without vector quantization, with training and scaling recipes. | 1974 |
| Emu3 | https://github.com/baaivision/Emu3 | Library | Emu3 next-token-prediction multimodal model for text, image and video, with training and evaluation code. | 2455 |
| chameleon | https://github.com/facebookresearch/chameleon | Library | Mixed-modal early-fusion Chameleon tokenizer, weights and inference code (archived; training details in the paper). | 2101 |
| Sana | https://github.com/NVlabs/Sana | Library | SANA efficient linear-diffusion-transformer training and inference code, including high-resolution recipes. | 10050 |
| Lumina-DiMOO | https://github.com/Alpha-VLLM/Lumina-DiMOO | Library | Unified discrete-diffusion framework for multimodal understanding and image generation with training code. | 1030 |

### B. Vision-language (VLM) training

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| LLaVA | https://github.com/haotian-liu/LLaVA | Library | Original visual instruction tuning codebase (pretrain + instruction-tuning stages) for LLaVA/LLaVA-1.5. | 25104 |
| LLaVA-NeXT | https://github.com/LLaVA-VL/LLaVA-NeXT | Library | LLaVA-NeXT / LLaVA-OneVision training code, data pipelines and recipes for any-resolution VLMs. | 4733 |
| LLaVA-OneVision-2.5 | https://github.com/EvolvingLMMs-Lab/LLaVA-OneVision-2.5 | Library | Actively maintained LLaVA-OneVision 2.5 training stack with data mix, model and RL recipes. | 1278 |
| InternVL | https://github.com/OpenGVLab/InternVL | Library | InternVL family training and evaluation codebase for scaling vision encoders and VLMs up to 78B. | 10177 |
| Qwen3-VL | https://github.com/QwenLM/Qwen3-VL | Library | Official Qwen3-VL repository (which also hosts the Qwen2.5-VL code/recipes) with Finetune and inference tooling. | 20353 |
| Molmo | https://github.com/allenai/molmo | Library | Open Molmo training/evaluation code and PixMo data pipeline for fully open vision-language models. | 951 |
| Molmo2 | https://github.com/allenai/molmo2 | Library | Molmo2 fully open VLM family with training code, data and video/multi-image capabilities. | 778 |
| smollm (SmolVLM) | https://github.com/huggingface/smollm | Library | SmolLM/SmolVLM training cookbook, data and recipes for small efficient LMs and VLMs. | 3985 |
| prismatic-vlms | https://github.com/TRI-ML/prismatic-vlms | Library | Prismatic VLMs: modular training code for controlled studies of vision backbones, connectors and data. | 1034 |
| cambrian | https://github.com/cambrian-mllm/cambrian | Library | Cambrian-1 vision-centric multimodal LLM training code and CAMI evaluation suite. | 2012 |
| open_clip | https://github.com/mlfoundations/open_clip | Library | Open CLIP training code for contrastive image-text models (laion, DataComp, SigLIP-loss) with reproducible recipes. | 14339 |
| big_vision | https://github.com/google-research/big_vision | Library | Google's scalable vision training codebase behind SigLIP, SigLIP 2 and related vision backbones. | 3589 |
| dinov2 | https://github.com/facebookresearch/dinov2 | Library | DINOv2 self-supervised vision encoder training, evaluation and dense-feature code. | 13644 |
| dinov3 | https://github.com/facebookresearch/dinov3 | Library | DINOv3 self-supervised vision foundation model training and inference code, weights and recipes. | 11955 |
| MiniCPM-V | https://github.com/OpenBMB/MiniCPM-V | Library | MiniCPM-V/o series on-device multimodal LLM code, training recipes and inference stack. | 27278 |

### C. Video / world-model training

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| Open-Sora | https://github.com/hpcaitech/Open-Sora | Library | Fully open video generation stack (video VAE, DiT, data pipeline, training and inference) for Open-Sora 1.x/2.0. | 30001 |
| Open-Sora-Plan | https://github.com/PKU-YuanGroup/Open-Sora-Plan | Library | Open-source plan/reproduction of Sora-style video generation with training code for sparse DiT models. | 12217 |
| CogVideo | https://github.com/zai-org/CogVideo | Library | CogVideo/CogVideoX repository with inference, fine-tuning and LoRA training code for video diffusion. | 13409 |
| HunyuanVideo | https://github.com/Tencent-Hunyuan/HunyuanVideo | Library | HunyuanVideo training and inference codebase for large open video generation models. | 12948 |
| Wan2.2 | https://github.com/Wan-Video/Wan2.2 | Library | Wan2.2 (and Wan2.1) open video generation models with training/inference code and recipes. | 20367 |
| LTX-Video | https://github.com/Lightricks/LTX-Video | Library | LTX-Video realtime latent video diffusion models with training scripts and LoRA support. | 11781 |
| generative-models | https://github.com/Stability-AI/generative-models | Library | Stability AI's training/inference codebase for Stable Video Diffusion, SDXL and related generative models. | 27377 |
| Cosmos | https://github.com/NVIDIA/cosmos | Library | NVIDIA Cosmos world foundation model platform with video tokenizer, pretraining and post-training recipes. | 12653 |
| vjepa2 | https://github.com/facebookresearch/vjepa2 | Library | V-JEPA 2 self-supervised video world models for understanding, prediction and robot planning. | 5034 |
| FramePack | https://github.com/lllyasviel/FramePack | Library | Next-frame prediction video generation with anti-drifting sampling and training code for long clips. | 17492 |
| SkyReels-V2 | https://github.com/SkyworkAI/SkyReels-V2 | Library | Infinite-length film generative model with diffusion forcing training and inference code. | 7884 |

### D. Datasets

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| DataComp | https://github.com/mlfoundations/datacomp | Dataset | DataComp benchmarks and CommonPool curated web-scale image-text dataset with filtering baselines. | 800 |
| COYO-700M | https://github.com/kakaobrain/coyo-dataset | Dataset | COYO-700M large open image-text dataset with metadata, URLs and CLIP/ aesthetics scores (archived). | 1253 |
| FineVision | https://huggingface.co/datasets/HuggingFaceM4/FineVision | Dataset | ~24.3M curated, task-tagged VLM training samples over ~17.3M images. | - |
| PixMo | https://huggingface.co/datasets/allenai/pixmo-points | Dataset | PixMo collection (points, caps, counts, ask-model-anything) built for Molmo VLM training. | - |
| Cambrian-10M | https://huggingface.co/datasets/nyu-visionx/Cambrian-10M | Dataset | Cambrian-10M multimodal instruction/pretraining data mixture with task tags and sources. | - |
| LLaVA-Instruct-150K | https://huggingface.co/datasets/liuhaotian/LLaVA-Instruct-150K | Dataset | GPT-4-generated visual instruction data that defined the LLaVA instruction-tuning recipe. | - |
| OBELICS | https://huggingface.co/datasets/HuggingFaceM4/OBELICS | Dataset | Open web-scale filtered dataset of 141M interleaved image-text documents. | - |
| ShareGPT4V | https://github.com/ShareGPT4Omni/ShareGPT4V | Dataset | ShareGPT4V 1.2M highly descriptive image-text captions plus ShareGPT4V-Bench. | 265 |
| Panda-70M | https://github.com/snap-research/Panda-70M | Dataset | 70M diverse short video-caption pairs with a scalable video curation pipeline. | 708 |
| OpenVid-1M | https://github.com/NJU-PCALab/OpenVid-1M | Dataset | 1M+ open video-text pairs with detailed captions and a high-quality subset for video generation. | 488 |
| Koala-36M | https://github.com/KlingAIResearch/Koala-36M | Dataset | 36M curated video-caption dataset with an automated filtering and captioning pipeline. | 260 |

### E. Reports, papers & lists

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| DDPM | https://arxiv.org/abs/2006.11239 | Paper | Denoising Diffusion Probabilistic Models: the foundational diffusion training objective and noise schedule. | - |
| LDM | https://arxiv.org/abs/2112.10752 | Paper | Latent Diffusion Models: the paper behind Stable Diffusion's VAE + latent UNet design. | - |
| Classifier-Free Guidance | https://arxiv.org/abs/2207.12598 | Paper | Classifier-free diffusion guidance, the standard conditional training trick (random condition dropout). | - |
| Flow Matching | https://arxiv.org/abs/2210.02747 | Paper | Flow Matching for Generative Modeling: the simulation-free continuous normalizing flow objective. | - |
| Rectified Flow | https://arxiv.org/abs/2209.03003 | Paper | Rectified flow / reflow: straight-path transport that enables few-step generation. | - |
| DiT | https://arxiv.org/abs/2212.09748 | Paper | Scalable Diffusion Models with Transformers: replaces UNets with transformer denoisers and sets scaling recipes. | - |
| SiT | https://arxiv.org/abs/2401.08740 | Paper | SiT: interpolant/flow-matching transformers with systematic ablations against diffusion. | - |
| SD3 | https://arxiv.org/abs/2403.03206 | Paper | Scaling Rectified Flow Transformers for High-Resolution Image Synthesis: Stable Diffusion 3's MMDiT recipe. | - |
| FLUX.1 announcement | https://blackforestlabs.ai/announcing-black-forest-labs/ | Report | Black Forest Labs' FLUX.1 release: rectified-flow transformer family and model variants (no full paper). | - |
| Chameleon | https://arxiv.org/abs/2405.09818 | Paper | Chameleon: mixed-modal early-fusion foundation models using discrete visual tokens. | - |
| CLIP | https://arxiv.org/abs/2103.00020 | Paper | Learning Transferable Visual Models From Natural Language Supervision: contrastive image-text pretraining. | - |
| SigLIP / SigLIP 2 | https://arxiv.org/abs/2502.14786 | Paper | SigLIP 2 multilingual vision-language encoders; includes the original sigmoid-loss SigLIP recipe (arXiv:2303.15343). | - |
| DINOv2 | https://arxiv.org/abs/2304.07193 | Paper | DINOv2 self-supervised vision features without labels; training objective, data and distillation recipe. | - |
| DINOv3 | https://arxiv.org/abs/2508.10104 | Paper | DINOv3 self-supervised vision foundation models with Gram anchoring and data-scaling recipes. | - |
| LLaVA | https://arxiv.org/abs/2304.08485 | Paper | Visual Instruction Tuning: the LLaVA recipe for training VLMs on GPT-4-generated multimodal instructions. | - |
| LLaVA-OneVision | https://arxiv.org/abs/2408.03326 | Paper | LLaVA-OneVision: single model for single-image, multi-image and video with the task-transfer training recipe. | - |
| InternVL3 | https://arxiv.org/abs/2504.10479 | Paper | InternVL3: training and test-time recipes for open-source multimodal models. | - |
| Qwen2.5-VL | https://arxiv.org/abs/2502.13923 | Paper | Qwen2.5-VL technical report: dynamic-resolution ViT + MRoPE training and document/agent data recipes. | - |
| Molmo & PixMo | https://arxiv.org/abs/2409.17146 | Paper | Molmo and PixMo: open weights and fully open data pipeline for state-of-the-art VLMs. | - |
| Gemma 3 | https://arxiv.org/abs/2503.19786 | Paper | Gemma 3 technical report covering the 4B-27B multimodal (SigLIP vision encoder) training setup. | - |
| Llama 4 multimodal | https://ai.meta.com/blog/llama-4-multimodal-intelligence/ | Report | Meta's Llama 4 release explaining the early-fusion native multimodal MoE architecture. | - |
| V-JEPA 2 | https://arxiv.org/abs/2506.09985 | Paper | V-JEPA 2: self-supervised video pretraining, video-language alignment and robot planning recipe. | - |
| Sora | https://openai.com/index/sora/ | Report | OpenAI Sora announcement: video generation as world simulation, with the public system/technical material. | - |
| Veo | https://deepmind.google/models/veo/ | Report | Google DeepMind Veo overview: latest video generation models, capabilities and public documentation. | - |
| CogVideoX | https://arxiv.org/abs/2408.06072 | Paper | CogVideoX: text-to-video diffusion with an expert transformer and 3D causal VAE. | - |
| Open-Sora tech report | https://arxiv.org/abs/2412.20404 | Paper | Open-Sora: open-source efficient video production recipe (architecture, data filtering, training). | - |
| HunyuanVideo | https://arxiv.org/abs/2412.03603 | Paper | HunyuanVideo: systematic framework for large open video generative models and data curation. | - |
| Wan | https://arxiv.org/abs/2503.20314 | Paper | Wan: open and advanced large-scale video generative model training and data recipe. | - |
| Awesome-Video-Diffusion | https://github.com/showlab/Awesome-Video-Diffusion | List | Curated list of video diffusion/generation papers, code and project pages. | 5864 |
| Awesome-Text-to-Image | https://github.com/Yutong-Zhou-cv/Awesome-Text-to-Image | List | Curated list of image generation resources, datasets, models and papers. | 2447 |

---

## 06 · Computer-use, robotics & action (VLA)

Robotics / VLA training frameworks, computer-use / GUI agent training, datasets, benchmarks and environments, and reports and papers.

### A. Robotics / VLA training frameworks & repos

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| LeRobot | https://github.com/huggingface/lerobot | Framework | Hugging Face's end-to-end robot-learning library: datasets, policies (ACT, Diffusion, SmolVLA, pi0), training and eval tooling | 29588 |
| OpenVLA | https://github.com/openvla/openvla | Library | 7B open vision-language-action model trained on 970k Open X-Embodiment episodes, with LoRA fine-tuning code | 7429 |
| OpenVLA-OFT | https://github.com/moojink/openvla-oft | Recipe | Fine-tuning recipe for OpenVLA with parallel decoding, action chunking and continuous actions (much faster inference) | 1457 |
| Octo | https://github.com/octo-models/octo | Library | Transformer diffusion policy (Octo) pretrained on 800k OXE trajectories; fine-tuning and new-embodiment recipes | 1875 |
| openpi (pi0 / pi0.5) | https://github.com/Physical-Intelligence/openpi | Library | Physical Intelligence's open codebase: pi0, pi0-FAST and pi0.5 checkpoints plus training and serving code | 15055 |
| Isaac GR00T | https://github.com/NVIDIA/Isaac-GR00T | Library | NVIDIA's open humanoid foundation-model series (N1 through N1.7) with fine-tuning, post-training and simulation eval scripts | 8511 |
| Isaac Lab | https://github.com/isaac-sim/IsaacLab | Framework | Unified GPU robot-learning framework on Isaac Sim for RL, imitation learning and VLA post-training | 8912 |
| SmolVLA | https://huggingface.co/lerobot/smolvla_base | Recipe | Compact ~450M VLA policy (SmolVLA) with released base checkpoint and LeRobot training recipe | - |
| TinyVLA | https://github.com/liyaxuanliyaxuan/TinyVLA | Library | Fast, data-efficient VLA with a tiny LLaVA-Pythia backbone (0.4B–1.3B), RA-L 2025; training and eval scripts | 96 |
| RDT-1B | https://github.com/thu-ml/RoboticsDiffusionTransformer | Library | 1B-parameter diffusion foundation model for bimanual manipulation pretrained on 1M+ episodes; fine-tuning code | 1827 |
| ALOHA | https://github.com/tonyzhaozh/aloha | Library | Low-cost bimanual teleoperation hardware plus the ACT imitation-learning stack | 2382 |
| ACT | https://github.com/tonyzhaozh/act | Library | Action Chunking with Transformers: the imitation-learning algorithm behind ALOHA | 2384 |
| Diffusion Policy | https://github.com/real-stanford/diffusion_policy | Library | Visuomotor policy learning via action diffusion (RSS 2023); reference PyTorch implementation and baselines | 4783 |
| 3D Diffusion Policy | https://github.com/YanjieZe/3D-Diffusion-Policy | Library | 3D point-cloud visuomotor diffusion policy (RSS 2024) with sim-to-real training code | 1478 |
| robomimic | https://github.com/ARISE-Initiative/robomimic | Framework | Modular framework for robot learning from demonstrations (BC, IQL, HBC) built on robosuite | 1628 |
| ManiSkill | https://github.com/mani-skill/ManiSkill | Framework | GPU-parallelized manipulation simulator and benchmark (ManiSkill3) for training and evaluating policies | 3605 |

### B. Computer-use / GUI agent training repos

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| OpenCUA | https://github.com/xlang-ai/OpenCUA | Framework | Open computer-use agent family (OpenCUA-7B/32B) with the AgentNet data pipeline and AgentNetTool (NeurIPS 2025 Spotlight) | 889 |
| UI-TARS | https://github.com/bytedance/UI-TARS | Library | ByteDance's native GUI agent model code and checkpoints; archived/read-only as of retrieval | 11716 |
| UI-TARS-desktop | https://github.com/bytedance/UI-TARS-desktop | Framework | Open-source multimodal agent stack (desktop app, UI-TARS SDK, agent infra); archived/read-only as of retrieval | 39603 |
| ShowUI | https://github.com/showlab/ShowUI | Library | Lightweight end-to-end vision-language-action model for GUI agents (UI-guided token selection, visual token pruning), CVPR 2025 | 1939 |
| OS-Atlas | https://github.com/OS-Copilot/OS-Atlas | Library | Foundation GUI action model with large-scale cross-platform grounding data and pretrained checkpoints | 463 |
| Aguvis | https://github.com/xlang-ai/aguvis | Framework | Unified pure-vision GUI agents with explicit planning and grounding (Aguvis-72B, data, training recipes), ICML 2025 | 396 |
| Magma | https://github.com/microsoft/Magma | Library | Foundation model for multimodal agents (Set-of-Mark and Trace-of-Mark training) for UI and robot action, CVPR 2025 | 1949 |
| Agent-S | https://github.com/simular-ai/Agent-S | Framework | Simular's open computer-use agent framework (Agent S / S2 / S3) with GUI grounding, memory and MCP tooling | 13260 |
| OS-Copilot | https://github.com/OS-Copilot/OS-Copilot | Framework | Self-improving OS-level agent framework (FRIDAY) for automating computer tasks | 1802 |
| CogAgent | https://github.com/zai-org/CogAgent | Library | Open VLM-based end-to-end GUI agent (CogAgent-9B/18B) for screenshot understanding and high-resolution grounding | 1202 |
| MobileAgent | https://github.com/X-PLUG/MobileAgent | Framework | Mobile-Agent family of mobile GUI agents (v1 to v3) with multi-agent navigation and evaluation code | 9454 |
| AppAgent | https://github.com/TencentQQGYLab/AppAgent | Framework | Multimodal LLM smartphone agent that learns to operate apps through exploration and builds a reusable skill library | 6936 |
| GUI-Actor | https://github.com/microsoft/GUI-Actor | Library | Coordinate-free GUI visual grounding via an action-attention head (NeurIPS 2025) with training and inference code | 425 |
| browser-use | https://github.com/browser-use/browser-use | Framework | High-star browser-automation framework for AI agents; inference/runtime layer rather than a training repo | 123953 |
| OpenHands | https://github.com/OpenHands/OpenHands | Framework | Open platform for AI software/computer agents with sandboxed runtimes, event streams and replayable agent trajectories | 95925 |
| Cradle | https://github.com/BAAI-Agents/Cradle | Framework | General Computer Control agent framework: reason, self-improve and curate skills for GUI and game tasks | 2619 |

### C. Datasets

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| Open X-Embodiment | https://github.com/google-deepmind/open_x_embodiment | Dataset | Colab and data pointers for 1M+ real robot trajectories across 22 embodiments, plus RT-X model checkpoints | 2121 |
| DROID | https://github.com/droid-dataset/droid | Dataset | Large-scale in-the-wild Franka manipulation dataset (76k trajectories, 564 scenes, 350 hours) with tools and loaders | 479 |
| DROID-100 | https://huggingface.co/datasets/lerobot/droid_100 | Dataset | 100-episode LeRobot-format subset of DROID for quick training runs and prototyping | - |
| BridgeData V2 | https://github.com/rail-berkeley/bridge_data_v2 | Dataset | Diverse, large-scale WidowX manipulation dataset (24k trajectories, 50k+ episodes) for data-scaling studies | 296 |
| AgiBot World | https://github.com/OpenDriveLab/AgiBot-World | Dataset | Large-scale real-world manipulation platform and dataset (1M+ trajectories) with models and benchmark | 3237 |
| RH20T | https://github.com/rh20t/rh20t_api | Dataset | Contact-rich real-robot dataset for one-shot skill learning (147 tasks) with vision, force/tactile and audio streams | 119 |
| LeRobot Datasets | https://huggingface.co/lerobot | Dataset | Hugging Face hub of LeRobot-format robot datasets (ALOHA, PushT, LIBERO, DROID, SO-101, ...) ready for training | - |
| MimicGen | https://github.com/NVlabs/mimicgen | Dataset | Data-generation system that synthesizes large-scale manipulation demonstrations from a handful of human demos | 683 |
| RLDS | https://github.com/google-research/rlds | Library | Episodic RLDS dataset format and TFDS loading utilities used by Open X-Embodiment (archived, still the canonical format) | 491 |
| AITW | https://github.com/google-research/google-research/tree/master/android_in_the_wild | Dataset | Android in the Wild: large-scale Android device-control dataset (715k episodes); stars are for the google-research monorepo | 39834 |
| GUI Odyssey | https://github.com/OpenGVLab/GUI-Odyssey | Dataset | Cross-app mobile GUI navigation dataset: 8,834 episodes, 212 apps, 6 task types (ICCV 2025) | 162 |

### D. Benchmarks & environments

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| LIBERO | https://github.com/Lifelong-Robot-Learning/LIBERO | Benchmark | 130 language-conditioned manipulation tasks across 4 suites for lifelong robot learning and VLA evaluation | 2634 |
| SimplerEnv | https://github.com/simpler-env/SimplerEnv | Benchmark | Simulation environments for evaluating and reproducing real-world manipulation policies (RT-1, RT-1-X, Octo) | 1198 |
| RoboTwin 2.0 | https://github.com/RoboTwin-Platform/RoboTwin | Benchmark | Scalable bimanual data generator and benchmark with strong domain randomization (ICML 2026) | 3138 |
| VLABench | https://github.com/OpenMOSS/VLABench | Benchmark | Large-scale benchmark for language-conditioned manipulation with long-horizon reasoning tasks | 482 |
| CALVIN | https://github.com/mees/calvin | Benchmark | Benchmark and environment for language-conditioned long-horizon manipulation policy learning | 1010 |
| RoboCasa | https://github.com/robocasa/robocasa | Benchmark | Large-scale simulation of everyday household tasks for training and evaluating generalist robots | 1923 |
| WebArena | https://github.com/web-arena-x/webarena | Benchmark | Realistic self-hosted web environment for building and evaluating autonomous web agents | 1658 |
| VisualWebArena | https://github.com/web-arena-x/visualwebarena | Benchmark | Benchmark for multimodal web agents on realistic visual web tasks | 489 |
| OSWorld | https://github.com/xlang-ai/OSWorld | Benchmark | Real computer-environment benchmark for open-ended multimodal OS agents (Ubuntu/Windows/macOS VM tasks) | 3320 |
| Mind2Web | https://github.com/OSU-NLP-Group/Mind2Web | Benchmark | Dataset and benchmark for generalist web agents on real-world websites, with the MindAct baseline | 1040 |
| AndroidWorld | https://github.com/google-research/android_world | Benchmark | Dynamic benchmark environment for autonomous agents on Android (116 tasks across 20 apps) | 1054 |
| WebVoyager | https://github.com/MinorJerry/WebVoyager | Benchmark | End-to-end web agent with LMMs plus an evaluation benchmark on live websites | 1132 |
| Windows Agent Arena | https://github.com/microsoft/WindowsAgentArena | Benchmark | Scalable Windows OS platform for benchmarking multimodal agents on real desktop tasks | 931 |
| WorkArena | https://github.com/ServiceNow/WorkArena | Benchmark | Web-agent benchmark of common knowledge-work tasks on ServiceNow, with BrowserGym integration | 285 |
| BrowserGym | https://github.com/ServiceNow/BrowserGym | Benchmark | Unified Gym-style environment and harness for web-task automation benchmarks | 1464 |
| AgentBench | https://github.com/THUDM/AgentBench | Benchmark | Multi-environment benchmark evaluating LLMs as agents (OS, DB, web, games, etc.), ICLR 2024 | 3861 |
| ScreenSpot-Pro | https://github.com/likaixin2000/ScreenSpot-Pro-GUI-Grounding | Benchmark | GUI grounding benchmark for professional high-resolution computer use (1,581 tasks; data and eval code) | 395 |

### E. Reports, papers & lists

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| OpenVLA paper | https://arxiv.org/abs/2406.09246 | Paper | OpenVLA: open-source 7B VLA model trained on 970k OXE trajectories that beats larger closed baselines | - |
| Octo paper | https://arxiv.org/abs/2405.12213 | Paper | Octo: open generalist robot policy (transformer diffusion) trained on 800k trajectories | - |
| pi0 paper | https://arxiv.org/abs/2410.24164 | Paper | pi0: flow-matching vision-language-action foundation model for general robot control | - |
| pi0.5 paper | https://arxiv.org/abs/2504.16054 | Paper | pi0.5: VLA model with open-world generalization via co-training on heterogeneous data | - |
| pi0.5 blog | https://www.physicalintelligence.company/blog/pi05 | Report | Physical Intelligence's public report on pi0.5 open-world generalization and long-horizon tasks | - |
| GR00T N1 paper | https://arxiv.org/abs/2503.14734 | Paper | GR00T N1: open foundation model for generalist humanoid robots with a dual-system architecture | - |
| SmolVLA paper | https://arxiv.org/abs/2506.01844 | Paper | SmolVLA: affordable, efficient VLA trained on community data (companion blog: huggingface.co/blog/smolvla) | - |
| RDT-1B paper | https://arxiv.org/abs/2410.07864 | Paper | RDT-1B: diffusion foundation model for bimanual manipulation | - |
| AgiBot World paper | https://arxiv.org/abs/2503.06669 | Paper | AgiBot World Colosseo: large-scale real-world manipulation platform, dataset and GO-1 model | - |
| DROID paper | https://arxiv.org/abs/2403.12945 | Paper | DROID: large-scale in-the-wild robot manipulation dataset | - |
| Open X-Embodiment paper | https://arxiv.org/abs/2310.08864 | Paper | Open X-Embodiment: pooling robot data across institutions and embodiments, plus RT-X models | - |
| OpenCUA paper | https://arxiv.org/abs/2508.09123 | Paper | OpenCUA: open foundations for computer-use agents (data pipeline, AgentNet, models) | - |
| UI-TARS paper | https://arxiv.org/abs/2501.12326 | Paper | UI-TARS: native end-to-end GUI agent with perception, grounding, action and memory | - |
| UI-TARS-2 Technical Report | https://arxiv.org/abs/2509.02544 | Report | UI-TARS-2: GUI agent trained with multi-turn reinforcement learning in a unified sandbox | - |
| OpenAI Computer-Using Agent | https://openai.com/index/computer-using-agent/ | Report | OpenAI's Operator / CUA report on training a computer-using agent with reinforcement learning | - |
| Anthropic computer use | https://www.anthropic.com/news/3-5-models-and-computer-use | Report | Anthropic's launch of computer use in Claude 3.5 Sonnet (perception-reasoning-action loop) | - |
| Google Project Mariner | https://deepmind.google/technologies/project-mariner/ | Report | Google DeepMind's browser-controlling Gemini agent research prototype | - |
| Gemini 2.5 Computer Use | https://blog.google/technology/google-deepmind/gemini-computer-use-model/ | Report | Google's Gemini 2.5 Computer Use model for GUI control via API | - |
| Awesome-VLA | https://github.com/yueen-ma/Awesome-VLA | List | Curated list of vision-language-action models and related resources | 712 |
| awesome-computer-use | https://github.com/ranpox/awesome-computer-use | List | Curated list of computer-use GUI agents: papers, blogs, benchmarks and projects | 593 |

---

## 07 · Inference engineering

Libraries, engines, kernels, tools and references for inference engineering: serving engines and runtimes, attention/GEMM kernels, quantization, speculative decoding, KV-cache and long-context memory, constrained decoding, compilers, graph capture, routers, multi-LoRA serving, benchmarks and research references.

### A - Serving engines & runtimes

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| vllm | https://github.com/vllm-project/vllm | Engine | High-throughput LLM serving engine: PagedAttention, continuous batching, prefix caching, TP/PP, speculative decoding, multi-LoRA | 99215 |
| sglang | https://github.com/sgl-project/sglang | Engine | High-performance serving framework: RadixAttention prefix caching, compressed-FSM structured output, rollout engine for RL | 40053 |
| TensorRT-LLM | https://github.com/NVIDIA/TensorRT-LLM | Engine | NVIDIA's compiled inference engine: FP8/FP4, in-flight batching, speculative decoding, multi-node on NVIDIA GPUs | 15317 |
| llama.cpp | https://github.com/ggml-org/llama.cpp | Runtime | C/C++ LLM inference for CPUs and consumer GPUs; GGUF quantization, broad hardware support, local-first | 140014 |
| ollama | https://github.com/ollama/ollama | Runtime | Local LLM runner and model manager built on llama.cpp with an OpenAI-compatible API | 190884 |
| text-generation-inference | https://github.com/huggingface/text-generation-inference | Engine | Hugging Face production serving for Transformers models: continuous batching, sharding, quantized kernels | 10866 |
| lmdeploy | https://github.com/InternLM/lmdeploy | Engine | LMDeploy serving toolkit: TurboMind engine, persistent batching, W4A16/AWQ quantization, vision-language support | 8179 |
| mlc-llm | https://github.com/mlc-ai/mlc-llm | Compiler/Runtime | Compile models with TVM Unity for GPUs, phones and browsers; universal deployment | 23543 |
| exllamav2 | https://github.com/turboderp-org/exllamav2 | Engine | Fast mixed-precision (EXL2) inference library for consumer GPUs | 4665 |
| dynamo | https://github.com/ai-dynamo/dynamo | Serving framework | NVIDIA Dynamo: distributed inference serving - disaggregated prefill/decode, KV-aware routing, autoscaling | 8746 |
| llm-d | https://github.com/llm-d/llm-d | Serving stack | Kubernetes-native distributed inference stack: KV-cache aware routing, disaggregation, vLLM/SGLang backends | 5509 |
| triton-inference-server | https://github.com/triton-inference-server/server | Server | Triton Inference Server: multi-framework model serving with dynamic batching, ensembles and metrics | 11220 |
| OpenLLM | https://github.com/bentoml/OpenLLM | Serving | Package and serve open models with OpenAI-compatible endpoints on BentoCloud or self-hosted | 12635 |
| inference | https://github.com/xorbitsai/inference | Serving | Xinference: serve LLM, embedding, vision and audio models through one API across clusters | 9733 |
| PowerInfer | https://github.com/Tiiny-AI/PowerInfer | Research engine | Consumer-GPU LLM serving with activation sparsity and hybrid CPU/GPU offloading | 9927 |
| BitNet | https://github.com/microsoft/BitNet | Runtime | bitnet.cpp: official 1-bit LLM inference framework for CPU/GPU | 42912 |
| openvino.genai | https://github.com/openvinotoolkit/openvino.genai | Runtime | OpenVINO GenAI: optimized LLM/VLM inference on Intel CPUs, GPUs and NPUs | 651 |
| onnxruntime | https://github.com/microsoft/onnxruntime | Runtime | Cross-platform inference engine with GenAI tooling for ONNX models | 235 |
| LiteRT | https://github.com/google-ai-edge/LiteRT | Runtime | LiteRT (formerly TFLite): on-device inference runtime for mobile and edge | 3759 |
| executorch | https://github.com/pytorch/executorch | Runtime | ExecuTorch: PyTorch on-device inference for mobile, embedded and desktop | 5248 |
| ktransformers | https://github.com/kvcache-ai/ktransformers | Engine | KTransformers: CPU/GPU heterogeneous inference and fine-tuning for large MoE models | 19805 |

### B - Kernels & attention

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| flash-attention | https://github.com/Dao-AILab/flash-attention | Kernel | FlashAttention 2/3: IO-aware exact attention CUDA kernels | 25465 |
| flashinfer | https://github.com/flashinfer-ai/flashinfer | Kernel library | Kernel library and generator for LLM serving: paged attention, sampling, GEMM, MLA, MoE | 7146 |
| FlashMLA | https://github.com/deepseek-ai/FlashMLA | Kernel | DeepSeek's multi-head latent attention (MLA) kernels for Hopper GPUs | 13379 |
| DeepGEMM | https://github.com/deepseek-ai/DeepGEMM | Kernel | DeepSeek's FP8 GEMM kernel library (Hopper, JIT-compiled) | 9289 |
| cutlass | https://github.com/NVIDIA/cutlass | Library | CUDA templates for GEMM, convolution and attention kernels | 10851 |
| triton | https://github.com/triton-lang/triton | Compiler | Triton language and compiler for high-performance GPU kernels | 20790 |
| tilelang | https://github.com/tile-ai/tilelang | DSL | TileLang: tile-based DSL for writing high-performance GPU kernels | 9153 |
| ThunderKittens | https://github.com/HazyResearch/ThunderKittens | Library | Tile-based CUDA primitives for fast attention and GEMM kernels | 3840 |
| xformers | https://github.com/facebookresearch/xformers | Library | Optimized transformer building blocks and attention kernels | 10594 |
| Liger-Kernel | https://github.com/linkedin/Liger-Kernel | Kernel | Triton kernels for LLM training and inference (fused ops) | 6739 |
| TransformerEngine | https://github.com/NVIDIA/TransformerEngine | Library | FP8/FP4 training and inference for transformers on NVIDIA GPUs | 3641 |
| SageAttention | https://github.com/thu-ml/SageAttention | Kernel | SageAttention: quantized attention with INT8/FP8 for faster inference | 4048 |
| marlin | https://github.com/IST-DASLab/marlin | Kernel | Marlin: FP16xINT4 tensor-core kernels for fast 4-bit weight inference | 1192 |
| flash-linear-attention | https://github.com/fla-org/flash-linear-attention | Library | Fast linear-attention kernels and layers (GLA, Mamba-like and others) | 6158 |
| DeepEP | https://github.com/deepseek-ai/DeepEP | Communication | Expert-parallel all-to-all communication library for MoE training and inference | 10535 |

### C - Quantization

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| llm-compressor | https://github.com/vllm-project/llm-compressor | Toolkit | vLLM's quantization toolkit: FP8, INT8, INT4, W4A16 and KV-cache quantization recipes | 4045 |
| bitsandbytes | https://github.com/bitsandbytes-foundation/bitsandbytes | Library | 8/4-bit quantization primitives for PyTorch (LLM.int8, NF4, QLoRA) | 8578 |
| auto-round | https://github.com/intel/auto-round | Toolkit | AutoRound: sign-gradient INT2-4 quantization with accuracy and speed | 1727 |
| neural-compressor | https://github.com/intel/neural-compressor | Toolkit | Intel Neural Compressor: quantization, pruning and sparsity for CPUs/GPUs/NPUs | 2742 |
| smoothquant | https://github.com/mit-han-lab/smoothquant | Research | SmoothQuant: training-free W8A8 quantization for LLMs | 1705 |
| QServe | https://github.com/mit-han-lab/omniserve | Research | QServe: W4A8 LLM serving on GPUs | 869 |
| gptq | https://github.com/IST-DASLab/gptq | Research | GPTQ: post-training quantization for generative pre-trained transformers | 2411 |
| AutoGPTQ | https://github.com/AutoGPTQ/AutoGPTQ | Toolkit | GPTQ quantization with Hugging Face and vLLM integration | 5063 |
| AutoAWQ | https://github.com/casper-hansen/AutoAWQ | Toolkit | AutoAWQ: AWQ activation-aware weight quantization for LLMs | 2341 |
| hqq | https://github.com/dropbox/hqq | Library | HQQ: half-quadratic quantization for fast on-the-fly quantization | 967 |
| AQLM | https://github.com/Vahe1994/AQLM | Research | AQLM: additive quantization of LLMs down to ~2 bits | 1337 |
| quip-sharp | https://github.com/Cornell-RelaxML/quip-sharp | Research | QuIP#: lattice codebook quantization for LLMs | 614 |
| SpinQuant | https://github.com/facebookresearch/SpinQuant | Research | SpinQuant: learned rotations for LLM quantization | 446 |
| ao | https://github.com/pytorch/ao | Library | torchao: PyTorch-native quantization, sparsity and layout optimization | 3050 |
| TensorRT-Model-Optimizer | https://github.com/NVIDIA/Model-Optimizer | Toolkit | NVIDIA Model Optimizer: quantization, pruning and speculative decoding for TensorRT-LLM | 5845 |
| ik_llama.cpp | https://github.com/ikawrakow/ik_llama.cpp | Fork | Performance-focused llama.cpp fork with extra quantization formats | 3624 |
| ggml | https://github.com/ggml-org/ggml | Library | GGML tensor library powering llama.cpp and GGUF quantization | 16419 |

### D - Speculative & fast decoding

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| EAGLE | https://github.com/SafeAILab/EAGLE | Research | EAGLE: speculative sampling with feature-level draft models (EAGLE-2/3) | 2599 |
| Medusa | https://github.com/FasterDecoding/Medusa | Research | Medusa: multiple decoding heads for speculative sampling | 2782 |
| REST | https://github.com/FasterDecoding/REST | Research | REST: retrieval-based speculative decoding | 221 |
| SpecForge | https://github.com/sgl-project/SpecForge | Training | SpecForge: train speculative decoding draft models (EAGLE-3) at scale | 1334 |
| speculators | https://github.com/vllm-project/speculators | Toolkit | speculators: train, evaluate and store speculative decoding models for vLLM | 1033 |

### E - KV cache, memory & long-context

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| LMCache | https://github.com/LMCache/LMCache | Library | KV cache sharing and offloading layer across vLLM and SGLang engines | 12669 |
| Mooncake | https://github.com/kvcache-ai/Mooncake | Framework | KVCache-centric disaggregated serving and high-bandwidth transfer engine | 7330 |
| nixl | https://github.com/ai-dynamo/nixl | Library | NIXL: NVIDIA inference transfer library for low-latency KV/state movement | 1429 |
| kvpress | https://github.com/NVIDIA/kvpress | Library | KVPress: KV-cache compression methods and hooks | 1286 |
| H2O | https://github.com/FMInference/H2O | Research | H2O: heavy-hitter KV cache eviction | 542 |
| streaming-llm | https://github.com/mit-han-lab/streaming-llm | Research | StreamingLLM: attention sinks for unbounded-length streaming | 7273 |
| MInference | https://github.com/microsoft/MInference | Research | MInference: dynamic sparse attention for long-context prefill | 1232 |
| SnapKV | https://github.com/FasterDecoding/SnapKV | Research | SnapKV: prompt-aware KV cache compression | 341 |

### F - Structured & constrained decoding

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| outlines | https://github.com/dottxt-ai/outlines | Library | Outlines: structured generation and JSON-schema constrained decoding | 16066 |
| guidance | https://github.com/guidance-ai/guidance | Library | Guidance: constrained generation with interleaved control | 21834 |
| llguidance | https://github.com/guidance-ai/llguidance | Library | llguidance: fast grammar-guided token masking (JSON Schema, grammars) | 936 |
| xgrammar | https://github.com/mlc-ai/xgrammar | Library | XGrammar: near-zero-overhead constrained decoding used by vLLM and SGLang | 2063 |
| lm-format-enforcer | https://github.com/noamgat/lm-format-enforcer | Library | lm-format-enforcer: JSON/regex format enforcement for local LLMs | 2047 |
| jsonformer | https://github.com/1rgs/jsonformer | Library | JSONformer: constrained JSON decoding for LLMs | 4940 |

### G - Compilers, graph capture & runtimes

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| TensorRT | https://github.com/pytorch/TensorRT | Compiler | Torch-TensorRT: compile PyTorch models to TensorRT for inference | 3025 |
| TensorRT | https://github.com/NVIDIA/TensorRT | SDK | NVIDIA TensorRT: high-performance deep-learning inference optimizer and runtime | 13531 |
| tvm | https://github.com/apache/tvm | Compiler | TVM: deep-learning compiler stack | 13968 |
| iree | https://github.com/iree-org/iree | Compiler | IREE: MLIR-based compiler for ML models on GPUs, CPUs and accelerators | 4059 |
| openvino | https://github.com/openvinotoolkit/openvino | Runtime | OpenVINO: inference optimization toolkit for Intel hardware | 13903 |

### H - Routers, gateways & multi-LoRA serving

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| S-LoRA | https://github.com/S-LoRA/S-LoRA | Research | S-LoRA: serving thousands of concurrent LoRA adapters | 1919 |
| punica | https://github.com/punica-ai/punica | Library | Punica: multi-tenant LoRA serving with SGMV kernels | 1173 |
| RouteLLM | https://github.com/lm-sys/RouteLLM | Router | RouteLLM: cost-aware routing between large and small LLMs | 5795 |
| litellm | https://github.com/BerriAI/litellm | Gateway | LiteLLM: OpenAI-compatible proxy and gateway for 100+ LLM APIs | 65404 |
| gateway | https://github.com/Portkey-AI/gateway | Gateway | Portkey AI Gateway: fast routing and guardrails proxy over LLM APIs | 13535 |
| tensorzero | https://github.com/tensorzero/tensorzero | Gateway | TensorZero: LLM gateway with observability, evaluation and optimization | 11704 |

### I - Benchmarks & profiling

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| guidellm | https://github.com/vllm-project/guidellm | Benchmark | GuideLLM: benchmark serving frameworks and tune deployments against SLOs | 1860 |
| llmperf | https://github.com/ray-project/llmperf | Benchmark | LLMPerf: load-testing scripts for LLM APIs and servers | 1125 |
| evalscope | https://github.com/modelscope/evalscope | Benchmark | EvalScope: model and inference performance evaluation (accuracy + perf) | 3839 |

### J - Research, reference implementations & lists

| Name | Link | Type | What it is (1 line) | Stars |
|---|---|---|---|---|
| llama2.c | https://github.com/karpathy/llama2.c | Project | Train and run a llama-2 architecture in pure C; tiny inference reference | 20579 |
| gpt-fast | https://github.com/meta-pytorch/gpt-fast | Project | PyTorch-native text generation: torch.compile, quantization, speculative decoding | 6280 |
| litgpt | https://github.com/Lightning-AI/litgpt | Library | Recipe-style model code for training and inference of LLMs | 13795 |
| T-MAC | https://github.com/microsoft/T-MAC | Research | T-MAC: low-bit LLM inference on CPUs via table lookup | 1013 |
| Awesome-Efficient-LLM | https://github.com/horseee/Awesome-Efficient-LLM | List | Curated efficient LLM papers and repos (quantization, pruning, KV cache, serving) | 2049 |
| Accelerated-Generation-Techniques | https://github.com/Arenaa/Accelerated-Generation-Techniques | List | Survey list of accelerated generation techniques incl. speculative decoding | 11 |
| Awesome-LLM-System-Papers | https://github.com/AmadeusChan/Awesome-LLM-System-Papers | List | Curated LLM system papers (training, serving, inference) | 649 |
