import os
import re
import json
import time
import random
import subprocess
import urllib.parse
import requests
import asyncio

GEMINI_KEY = os.getenv("GEMINI_KEY")
VIDEO_DISCORD = os.getenv("VIDEO_DISCORD")
BOSS_ORDER = os.getenv("BOSS_ORDER", "Mysterious facts and secrets of the world")

def send_discord_msg(title, desc, color=3066993):
    if not VIDEO_DISCORD:
        return
    embed = {
        "title": title,
        "description": desc,
        "color": color,
        "footer": {"text": "UMMEHIBA TECH • Universal AI Video Studio"}
    }
    try:
        requests.post(VIDEO_DISCORD, json={"embeds": [embed]}, timeout=10)
    except Exception as e:
        print(f"Discord msg error: {e}")

def upload_video_to_discord(file_path, topic):
    if not VIDEO_DISCORD or not os.path.exists(file_path):
        return
    try:
        file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
        print(f"Generated video size: {file_size_mb:.2f} MB")
        
        if file_size_mb < 25:
            with open(file_path, "rb") as f:
                payload = {
                    "content": f"🎉 **Sir, aapki 3D Urdu Documentary Video Ready hai!**\n📌 **Topic:** `{topic}`\n• Language: Urdu Voiceover (No Watermark)\n• Duration: 1+ Minute (6 Scenes)\n\nNeeche direct play ya download karein:"
                }
                files = {"file": (file_path, f, "video/mp4")}
                requests.post(VIDEO_DISCORD, data=payload, files=files, timeout=90)
                print("Direct video uploaded to Discord!")
        else:
            send_discord_msg(
                "🎉 Video Ready (High Quality)!",
                f"Video render ho chuki hai ({file_size_mb:.1f}MB). GitHub Actions ke Artifacts se download karein."
            )
    except Exception as e:
        print(f"Error uploading video to Discord: {e}")

def generate_urdu_documentary_plan(topic):
    prompt = f"""
    You are an elite viral Urdu documentary director for YouTube. Write a thrilling 6-scene documentary script about: "{topic}".
    Total video duration must be 60 to 90 seconds.
    
    IMPORTANT RULES:
    1. 'voiceover_urdu' MUST be written in fluent Urdu Script (اردو رسم الخط) so the Urdu TTS engine reads it naturally with deep emotions.
    2. 'image_prompt' MUST be in English, highly detailed, photorealistic 8k, cinematic lighting, 3d render.
    
    Respond in STRICT JSON format (no markdown, no extra explanation):
    {{
      "scenes": [
        {{
          "scene_num": 1,
          "image_prompt": "Cinematic visual establishing shot of {topic}, dark moody atmosphere, volumetric lighting, 8k",
          "voiceover_urdu": "کیا آپ جانتے ہیں کہ اس راز کے پیچھے کی اصل حقیقت کیا ہے؟ ایک ایسا سچ جو برسوں سے دنیا سے چھپایا گیا۔"
        }},
        {{
          "scene_num": 2,
          "image_prompt": "Mysterious close-up historical details of {topic}, cinematic 3d render, dramatic shadows",
          "voiceover_urdu": "ماہرین اور تاریخ دان آج بھی اس گہرے معمے کو سلجھانے کی کوشش کر رہے ہیں، لیکن سوالات ختم نہیں ہوتے۔"
        }},
        {{
          "scene_num": 3,
          "image_prompt": "Epic grand perspective of {topic}, dramatic clouds and lighting, photorealistic masterpiece",
          "voiceover_urdu": "یہاں کچھ ایسے حیران کن واقعات رونما ہوئے جن کی سائنسی وضاحت آج کے جدید دور میں بھی ممکن نہیں۔"
        }},
        {{
          "scene_num": 4,
          "image_prompt": "Intricate structural and hidden elements of {topic}, ancient atmosphere, hyper-detailed",
          "voiceover_urdu": "سطح کے نیچے چھپے ہوئے وہ راز جن پر سے پردہ اٹھانا انسان کے لیے ہمیشہ سے ایک چیلنج رہا ہے۔"
        }},
        {{
          "scene_num": 5,
          "image_prompt": "Dramatic sunset over {topic}, golden hour cinematic glow, breathtaking 8k render",
          "voiceover_urdu": "وقت گزرنے کے ساتھ ساتھ یہ راز مزید گہرا ہوتا جا رہا ہے اور ہر کھوج ایک نئی کہانی بیان کرتی ہے۔"
        }},
        {{
          "scene_num": 6,
          "image_prompt": "Majestic starlit night sky over {topic}, epic cinematic wide shot, ultra hd",
          "voiceover_urdu": "یہ راز دنیا کے سب سے بڑے عجائبات میں سے ایک ہے۔ مزید حیرت انگیز تاریخی ویڈیوز کے لیے فالو کریں۔"
        }}
      ]
    }}
    """
    if GEMINI_KEY:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
            resp = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=18)
            if resp.status_code == 200:
                raw = resp.json()['candidates'][0]['content']['parts'][0]['text']
                clean = re.sub(r'```json\s*|\s*```', '', raw).strip()
                return json.loads(clean)
        except Exception as e:
            print(f"Gemini error: {e}")

    # Fallback Default 6-Scene Urdu Plan
    return {
        "scenes": [
            {"scene_num": 1, "image_prompt": f"Cinematic dark mysterious visual of {topic} 8k", "voiceover_urdu": "کیا آپ جانتے ہیں کہ اس راز کے پیچھے کی اصل حقیقت کیا ہے؟ ایک ایسا سچ جو دنیا سے چھپایا گیا۔"},
            {"scene_num": 2, "image_prompt": f"Mysterious underground details of {topic} cinematic 3d", "voiceover_urdu": "ماہرین اور تاریخ دان آج بھی اس گہرے معمے 
