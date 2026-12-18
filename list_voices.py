import asyncio
import edge_tts

async def main():
    voices = await edge_tts.list_voices()
    indian = [v for v in voices if "IN" in v.get("Locale", "")]
    for v in indian:
        print(f"{v['ShortName']} | {v['Locale']} | {v['Gender']} | Personalities: {v.get('VoicePersonalities', [])}")

if __name__ == "__main__":
    asyncio.run(main())
