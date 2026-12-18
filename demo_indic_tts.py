import asyncio
import os
import sys

# Ensure UTF-8 output on Windows console
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

# Ensure backend path is in sys.path
sys.path.insert(0, os.path.abspath("."))

from backend.app.services.indic_tts_service import indic_tts_engine

async def generate_demo():
    print("=" * 60)
    print("  Generating Expressive, Realistic Indian Voice Demos")
    print("=" * 60)

    # 1. Expressive Hindi / Hinglish with Attention & Emotion
    hindi_text = "अरे नमस्ते! मैं आपकी अपनी पर्सनल असिस्टेंट, आसिस हूँ। कहिए, आज क्या सुनने का मन है? आपका पसंदीदा गाना या कोई काम, बस एक बार कहिए!"
    print(f"\n[1/2] Synthesizing Expressive Hindi: '{hindi_text}'...")
    hindi_audio = await indic_tts_engine.synthesize_speech(
        text=hindi_text,
        lang="hi",
        gender="female"
    )
    with open("indic_tts_hindi_demo.mp3", "wb") as f:
        f.write(hindi_audio)
    print(f"-> Saved: indic_tts_hindi_demo.mp3 ({len(hindi_audio)} bytes)")

    # 2. Expressive Indian English (Neerja Expressive with Warmth & Attention)
    english_text = "Hey there! I am really glad to assist you. Everything is set up and working seamlessly on ASIS 1. What would you love to listen to today?"
    print(f"\n[2/2] Synthesizing Expressive Indian English: '{english_text}'...")
    english_audio = await indic_tts_engine.synthesize_speech(
        text=english_text,
        lang="en",
        gender="female"
    )
    with open("indic_tts_english_demo.mp3", "wb") as f:
        f.write(english_audio)
    print(f"-> Saved: indic_tts_english_demo.mp3 ({len(english_audio)} bytes)")

    print("\n" + "=" * 60)
    print("  SUCCESS! Both Expressive Demos Ready:")
    print("  1. indic_tts_hindi_demo.mp3    (Expressive Hindi with warmth & excitement)")
    print("  2. indic_tts_english_demo.mp3  (Neerja Expressive Neural Indian English)")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(generate_demo())
