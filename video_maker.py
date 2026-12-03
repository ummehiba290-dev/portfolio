import os
import sys
import json
import re
import time
import random
import urllib.parse
import subprocess
import requests
import asyncio
import edge_tts

GEMINI_KEY = os.getenv("GEMINI_KEY", "").strip()
DISCORD_WEBHOOK = (
    os.getenv("DISCORD_BOSS_WEBHOOK")
    or os.getenv("DISCORD_WEBHOOK_URL")
    or os.getenv("DISCORD_WEBHOOK")
    or ""
).strip()

def get_target_topic() -> str:
    if len(sys.argv) > 1 and sys.argv[1].strip():
        return sys.argv[1].strip()
    env_order = os.getenv("BOSS_ORDER", "").strip()
    if env_order and env_order.lower() not in ["make_video", "run_company", "meeting"]:
        return env_order
    return "Taj Mahal ke hairat angez raaz aur haqaiq"

def call_gemini(prompt: str) -> str:
    if not GEMINI_KEY:
        return ""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 1200}
    }
    try:
        r = requests.post(url, json=payload, timeout=30)
        data = r.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"[!] Gemini error: {e}")
        return ""

def generate_documentary_script(topic: str):
    prompt = f"""
You are a senior National Geographic / Discovery Channel documentary filmmaker.
Write an intensely detailed, mysterious, fact-filled 4-scene documentary script about the topic: "{topic}".

REQUIREMENTS:
1. Every scene must reveal a DEEP, fascinating, detailed mystery or fact about "{topic}".
2. Image prompts MUST be 100% strictly about "{topic}" and completely DIFFERENT from each other:
   - Scene 1: Ultra-wide epic aerial drone shot of {topic} at sunrise/golden hour, 8k cinematic photorealistic.
   - Scene 2: Extreme close-up macro detail shot of the architectural precision, carvings, or intricate materials of {topic}.
   - Scene 3: Dark mysterious underground vaults, hidden sealed doors, or secret chambers related to {topic}, dramatic shadows, hyperrealistic.
   - Scene 4: Breathtaking twilight reflection or majestic perspective of {topic} under the night sky, masterpiece octane render.

Return ONLY a valid JSON array of 4 scenes matching this exact schema:
[
  {{
    "scene_num": 1,
    "narration": "Deep captivating documentary sentence describing the grand scale (approx 15-20 words).",
    "image_prompt": "Cinematic description for Scene 1"
  }},
  {{
    "scene_num": 2,
    "narration": "Intriguing sentence explaining the intricate engineering or hidden details (approx 15-20 words).",
    "image_prompt": "Cinematic description for Scene 2"
  }},
  {{
    "scene_num": 3,
    "narration": "Mysterious sentence unveiling locked secrets, sealed rooms or unexplored history (approx 15-20 words).",
    "image_prompt": "Cinematic description for Scene 3"
  }},
  {{
    "scene_num": 4,
    "narration": "Powerful concluding insight leaving the viewer in awe (approx 15-20 words).",
    "image_prompt": "Cinematic description for Scene 4"
  }}
]
No markdown wrapping, no commentary. Just raw JSON array.
"""
    raw_response = call_gemini(prompt)
    if raw_response:
        try:
            cleaned = re.sub(r'```json\s*', '', raw_response)
            cleaned = re.sub(r'```', '', cleaned).strip()
            scenes = json.loads(cleaned)
            if isinstance(scenes, list) and len(scenes) == 4:
                print(f"[✓] Successfully generated 4 custom tailored scenes for: {topic}")
                return scenes
        except Exception as e:
            print(f"[!] JSON parsing failed: {e}")

    # 100% Dynamic Topic-Specific Fallback (NO MORE HARDCODED PYRAMIDS!)
    print(f"[*] Generating dynamic fallback tailored directly to: {topic}")
    return [
        {
            "scene_num": 1,
            "narration": f"Rising beyond the veil of time, the monumental wonder of {topic} holds mysteries that continue to stun modern historians.",
            "image_prompt": f"Grand majestic aerial cinematic drone shot of {topic}, golden hour morning light, photorealistic 8k, atmospheric mist, masterpiece"
        },
        {
            "scene_num": 2,
            "narration": "Beneath its surface lies unimaginable architectural genius, with alignments and carvings so precise they defy primitive tools.",
            "image_prompt": f"Macro architectural detail of {topic}, intricate historical craftsmanship, dramatic volumetric lighting, 8k octane render"
        },
        {
            "scene_num": 3,
            "narration": "Legends speak of sealed underground chambers and guarded archives concealed beneath the foundations for centuries.",
            "image_prompt": f"Mysterious dark sealed underground corridor inside {topic}, glowing historical lanterns, ancient stone vaults, cinematic dramatic shadows"
        },
        {
            "scene_num": 4,
            "narration": "Even today, as science investigates deeper, {topic} stands as an eternal testament to human brilliance and forgotten secrets.",
            "image_prompt": f"Breathtaking twilight view of {topic} under a starry 
