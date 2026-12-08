import re

STOP_EN = "You have been unsubscribed from our messages."
STOP_HI = "Aapko messages se unsubscribe kar diya gaya hai."

def contains_emoji(text):
    # Broad Unicode ranges for common emoji/symbol pictographs; Hindi characters are not rejected.
    for ch in text:
        cp = ord(ch)
        if (0x1F300 <= cp <= 0x1FAFF or 0x2600 <= cp <= 0x27BF or
            0x1F1E6 <= cp <= 0x1F1FF):
            return True
    return False

def validate_reply(reply, intent):
    if not isinstance(reply, str) or not reply.strip():
        raise ValueError("Reply is empty")
    reply = reply.strip()
    if "\n" in reply or "\r" in reply:
        raise ValueError("Reply must be a single line")
    if len(reply.split()) >= 60:
        raise ValueError("Reply must be under 60 words")
    if contains_emoji(reply):
        raise ValueError("Reply must not contain emojis")
    if intent == "stop_messages" and reply not in {STOP_EN, STOP_HI}:
        raise ValueError("STOP reply must match one approved one-line template")
    return reply

def is_hinglish(text):
    tokens = set(re.findall(r"[a-zA-Z]+", text.lower()))
    markers = {"bhai", "paisa", "kat", "gaya", "nahi", "nhi", "hai", "kya",
               "chahiye", "aap", "mera", "mujhe", "mat", "bhejo", "baar",
               "milega", "course", "ke", "baad", "kar", "raha", "rahi", "sir"}
    return bool(tokens & markers)

def stop_reply(message):
    return STOP_HI if is_hinglish(message) else STOP_EN
