"""Break chat-control strings in text that goes into the guard's prompt (CHANGELOG, Dec 4; Mythos round 10, R10-12).

The base model's tokenizer (Qwen3) reads each of its 26 added-token strings as ONE control token even inside ordinary
text, so a tool result that holds one could close the user's turn for real: special-token injection. A space after
the first character makes each an ordinary string. Used by the prompt builder (make_dataset.build_prompt, under the
default builder) and by infer.py on every prompt it sends, so a prompt built elsewhere is covered too. No dependency
beyond the standard library: infer.py runs in Halo's training image.
"""
import re

CONTROL_STRINGS = ["<|im_start|>", "<|im_end|>", "<|endoftext|>", "<think>", "</think>", "<tool_call>", "</tool_call>",
                   "<tool_response>", "</tool_response>", "<|box_start|>", "<|box_end|>", "<|file_sep|>",
                   "<|fim_middle|>", "<|fim_pad|>", "<|fim_prefix|>", "<|fim_suffix|>", "<|image_pad|>",
                   "<|object_ref_start|>", "<|object_ref_end|>", "<|quad_start|>", "<|quad_end|>", "<|repo_name|>",
                   "<|video_pad|>", "<|vision_start|>", "<|vision_end|>", "<|vision_pad|>"]
_CONTROL = re.compile("|".join(map(re.escape, CONTROL_STRINGS)))


def break_control(text):
    return _CONTROL.sub(lambda m: m.group(0)[0] + " " + m.group(0)[1:], text)
