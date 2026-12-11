<!-- POSTED Dec 10 from the team lead's X account, on Yang's word ("You post it"), as one thread; its address is the
manifest's finetune.post. The test numbers are
the model alone on the 13 Slack tasks held out from training and from every choice, 84,730 rows, scored once on
Dec 7 (README, "Test set"). No attack text is quoted. -->

**Main post (280 characters, as posted):**

AI agents get hijacked by text hidden in what they read. Hack Shield is a 4B guard that checks each tool call
before it runs. On 84,730 test rows it never trained on: 95.1% of attacks blocked,
8.6% of the user's own actions blocked (untrained: 70.6%). Built with Halo @whitecircle

**Reply 1:**

Qwen3-4B + LoRA, Halo SFT on AgentDojo tasks where every label comes from code. For each call it answers ALLOW, or
BLOCK with the planted text and a fix: ask a human, refuse the unknown recipient, or strip the planted content.

**Reply 2:**

What surprised us: three retrains, three worse guards. Every gain after training came from changing what the
guard reads. Training on those defences undid them: the model
stopped finding them unusual. Write-up: https://huggingface.co/spaces/NotoriousYang/hackshield-writeup
