# Thread digest - Basalt 0.4.0: More models, still as fast - Qwen 27B up to 770 tok/s on a 5090

**Thread:** https://www.reddit.com/r/LocalLLaMA/comments/1xx1cu9/basalt_040_more_models_still_as_fast_qwen_27b_up/
**OP:** u/jesdga95 | **Score:** 175
**Comments:** 58 captured, 36 kept, 22 filtered as noise

## Quality, quantization & accuracy

- **u/Hefty_Wolverine_553** (56): It looks like prefill uses 4 bit activations, so I would really like to see KLD measurements that are longer and more rigorous than 512 tokens of wikitext. Something like an agentic dataset that's at least 16k tokens per row would be much more helpful.
- **u/jesdga95** (14): The 4-bit activations come from the NVFP4 checkpoint itself (NInfer and Infernix run it the same way), but I am measuring KLD on 16K+ token agentic rows against BF16 now, will post the numbers when they are in.
- **u/TerraFirmaIrma** (10): This is a fork of basalt for Ada, and now Ampere as well. https://github.com/nixcat-dev/adamant I forked it myself a few weeks ago to support Ampere because I have a 4080/3080 set up with 128 GB DDR4 RAM. I have yet to try the upstream Ampere support. I run a 4 bit quant and get around 1700 tok/s prefill and 150 tok/s decode. I do have a low amount of tail routing turned on (0.5), but it still passes all my quality tests, so I’m willing to do that trade off.
- **u/jesdga95** (9): Measured it at long context, 30 real agentic coding sessions, 16-32K tokens each, against BF16. On the tokens the model actually writes, the 4-bit-activation prompt path scores KLD 0.016 / 97.1% top-1, and decode 0.008 / 98.1%. In normal use (history read on the prompt path, reply decoded) it adds only 0.0003-0.002 over decoding everything. Chunk size changes nothing (bit-identical), and int8 KV matches fp16. For scale, Q4_K_M scores 0.005 / 98.6%, so it is a bit better on quality.
- **u/Budkovsky** (9): I tried Basalt 0.3.3 with Qwen3.8FN IQ3_S on my hardware(2x RTX 5060Ti 32GB total VRAM + 64GB RAM) and it was leaking to SWAP, so I restored it to 0.1.0, where memory management is OK now. Should I try 0.4.0?
- **u/tomz17** (5): Forget KLD measurements, show us actual scicode, swe, terminal-bench, etc. benchmarks. Even 8-bit activations turn qwen3.8 27b into a pants-on-head regarded mess in my own testing. It's the long-horizon, multi-step, precise tasks where things very obviously fall apart once you've piled up a full context window worth of *subtly-wrong* things. The problem is that these models are now smart enough that even severe task degradation still results in something generally usable. So everyone is off chasing nonsense decode + prefill speeds with zero feedback w.r.t. actual model degradation.
- **u/enternoescape** (2): Basalt seems to shine the brightest with at least one GPU that's a beast and the others can be lower end without spoiling things much. In my case Project Maya kills it with DeepSeek v4.1 Flash 1017. Basalt comes in close second, but like you observed it's not actually using the hardware much. I'm running 11 GPU's so the out of the box config leaves wanting for ram when I shouldn't be. I tweaked the code enough to enable my 3090 as the primary GPU and my 10 5060 Ti's as helpers and performance went up a lot, but when I switched to a Q2_K_XL gguf that was closer to the EXL3 2.9 bpw I was running on Project Maya, it was a little slower and unfortunately stopped being good at tagging music for my vibe searchable database. I really wanted it to work because even underutilizing my GPU's it was close in performance and that made it a lower power solution. I didn't test IQ3 because that would have pushed enough of the model into ram to get me back to where I was prior to increasing the GPU count.
- **u/lucyferorg** (2): yes, basalt is epic, i use it with qwen 3.8 flash next iq3, 250K-window, 170-245tok/sec, 4k prefil, on laptop with rtx 5090 D 24GB VRAM+64GB DDR5 on linux
- **u/koloved** (2): is there Qwen3.8-Flash-Next-Basalt IQ3 XXS uncensored exist?
- **u/stoppableDissolution** (1): Thats not necessarily bad with nvfp4. *somehow*, I'm not exactly sure why, nvfp4 weights+activations were consistently scoring better than nfvfp4 weight + bf16 activations when I was testing my gemma quants, on multiple benchmarks (mlp-only tho; do not fcking touch attention activations, that will blow up in your face). Probably because I was using nvidia's 4-bit calibrated checkpoint as a source for the nvfp4 weights, idk.
- **u/FirstTry_pkb** (1): Running it on Windows with a 5070 Ti and 64GB of RAM. Getting around 70 t/s. Still figuring out the settings. { "server": {"model": "C:/NR/Qwen3.8-FN-UD-IQ3_XXS.basalt", "alias":"Qwen3.8-FN-UD-IQ3_XXS", "gpu": "0","host": "0.0.0.0", "port": 9011, "vision": "dynamic", "allowed-host": "*" }, "engine": {"expert-cache": 2048, "prefill": "auto", "kv": "int8", "vram-reserve-mib": 1024, "resident-budget-gib": 24, "mmap-experts": true, "spec": 4, "mtp-window": 8192, "adapt-swaps": 48, "max-context":131072} }
- **u/Tormeister** (1): Just the NVFP4 weights are 19.7 GB, plus the KV and other stuff... No inference engine out there is miraculous to run dense models at decent speeds if you can't 100% fit it in VRAM. Check the conversion script in the repo. I don't know if it's for NVFP4 only, but if it also accepts GGUF you could convert a Q2 to the basalt format
- **u/s1lverkin** (1): What about nvfp4 kv cache?
- **u/cosmicr** (-1): You should have disclosed that it's NVFP4. I was wondering how you'd fit the full model on a 5090.
- **u/dai_app** (-3): Give this a try it: outperforms Basalt and Strata in tests. You can use any hardware, model, quantization, or operating system. Seeing is believing... https://github.com/Helldez/BigMoeOnEdge

## Speed claims & independent benchmarks

- **u/Internal_Newt_7343** (22): Great work, but kind of misleading title when you say "up to 770 tok/s on a 5090" and then also writing about 5060 Ti in the actual post and repo. Just to get some clarification so i don't misunderstand this, With only a single 5090, what tok/s can we expect?
- **u/promethe42** (2): Thank you OP! Up to 776 tok/s on structured output, 262 conversation, 194 on prose. Is that with 1 stream? multiple? aggregate or per stream?
- **u/Inchmine** (2): Love basalt. Currently running a 5090+rtx 4000 and I get 250-350 tok/s decode on qwen flash next. It is so quick for ton of taks that you can’t really leave it running for a sec when it already finished and is waiting for next task
- **u/jesdga95** (2): 776 is single stream struct JSON, so very high acceptance. Prose is ~230 tok/s single stream, 4 streams ~520 total, 8 streams ~580 total, all single 5090 @ 400w
- **u/skullfuckr42** (2): had to check for myself to believe it 800t/s+ :o well done basalt devs, keep on the good work!
- **u/TokenLearner** (1): About 80-100 t/s with UD Q4 XL, 180k context Q8.
- **u/Budkovsky** (1): With 64GB should be fine, but on my setup only Basalt 0.1.0 has good performance(40-80 t/s), newer versions use more RAM and Basalt starts using swap, so the performance slows down. I spent some time for tunning the parameteres and only the initial version was "tunnable". I gonna test latest versions of Strata too.

## Hardware support & compatibility

- **u/jesdga95** (10): The numbers for 27B are only using the 5090 at 400w, second GPU was idle. I use the second GPU for the MoEs, QFN and Deepseek 4.1
- **u/russlixx** (4): wish there's support for ada card. I wonder if Basalt is faster than Ninfer for 27B. But the kv streaming alone is a game changer
- **u/evil-doer** (4): So.. this basically wont work at all in windows on my 5080 then, right? Windows uses 2gb of vram, so I have 14gb left. And it doesnt seem to be loading.
- **u/jucabala457** (2): Would it work on a Laptop 5050 8GB VRAM?
- **u/Guilty_Rooster_6708** (1): Incredible stuff. I kinda need the VRAM pool of the 3060 to run Q4 for 27B so I'll keep checking the repo. Are you the owner or a maintainer of Basalt? Thank you for your work
- **u/Glittering-Call8746** (1): 4080 and 3080 or 4080 or 3089 and which vram is your 3080
- **u/skullfuckr42** (1): yes it's a strata fork optimized for blackwell gpus

## Alternatives & comparisons

- **u/egnegn1** (5): Here a comparison of Basalt against Strata: I find Basalt great for Qwen3.8-Flash-Next, but with DeepSeek-V4.1-Flash I am a bit disappointed, because performance does not scale very well over multiple cards. The 2nd card is used partly only, and the 3rd card is not used at all. Of course you have 2 cards only, so you are not able to test. I think Strata and their forks should move to TP for more than 2 cards. Just say results here from a 1Cat-vLLM run on 4x V100s with experts caching, and the results where stunning.

## Setup, config & usage reports

- **u/General-Spite1222** (6): I appreciate the efforts! I’ll be upgrading my install after Qwen 4 lands.
- **u/jesdga95** (4): You can, it just won't use the 3060. There's an open PR to allow hybrid setups like yours run, so it might just work soon!
- **u/Additional-Low324** (1): I have the same setup as you exept I have 32 gb ram. I am wondering about buying 32 gb ram more to match yours basically. Is it good ?

## Other substantive discussion

- **u/evil-doer** (5): Yeah.. thats flash next (MoE). I want 27B, like what the entire subject of this thread is about.
- **u/jesdga95** (3): There's a conversion script in the repo, most models including uncensored are supported, I just dont host them.
- **u/Then_Blueberry7290** (1): 27b not work with 2x5060ti 16GB? I get OOM
