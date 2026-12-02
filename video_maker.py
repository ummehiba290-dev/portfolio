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
BOSS_ORDER = os.getenv("BOSS_ORDER", "Taj Mahal ke hairat angez raaz aur haqaiq")

def send_discord_msg(title, desc, color=3066993):
    if not VIDEO_DISCORD:
        return
    embed = {
        "title": title,
        "description": desc,
        "color": color,
        "footer": {"text": "UMMEHIBA TECH • Urdu AI Documentary Studio"}
    }
    try:
        requests.post(VIDEO_DISCORD, json={"embeds": [embed]}, timeout=10)
    except Exception:
        pass

def upload_video_to_discord(file_path, topic):
    if not VIDEO_DISCORD or not os.path.exists(file_path):
        return
    try:
        file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
        print(f"Generated video size: {file_size_mb:.2f} MB")
        
        if file_size_mb < 25:
            with open(file_path, "rb") as f:
                payload = {
                    "content": f"🎉 **Sir, Taj Mahal ki Urdu 3D Documentary Video Ready hai!**\n📌 **Topic:** `{topic}`\n• Language: Urdu Voiceover (No Watermark)\n• Duration: 1+ Minute (6 Scenes)\n\nNeeche direct play ya download karein:"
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
    You are a professional Urdu documentary director for YouTube. Write a thrilling 6-scene documentary script about "{topic}".
    Total video duration must be around 60 to 90 seconds.
    
    IMPORTANT:
    1. 'voiceover_urdu' MUST be written in fluent Urdu Script (اردو رسم الخط) so the Urdu TTS engine reads it naturally with emotions.
    2. 'image_prompt' MUST be in English, highly detailed, photorealistic 8k, cinematic lighting, 3d render.
    
    Respond in STRICT JSON format:
    {{
      "scenes": [
        {{
          "scene_num": 1,
          "image_prompt": "Cinematic aerial view of Taj Mahal at dark foggy midnight with glowing moon, dramatic volumetric lighting, 8k",
          "voiceover_urdu": "تاج محل کے بارے میں آپ جو کچھ جانتے ہیں، کیا وہ مکمل سچ ہے؟ یا اس سفید سنگ مرمر کے پیچھے کوئی گہرا راز چھپا ہے؟"
        }},
        {{
          "scene_num": 2,
          "image_prompt": "Mysterious underground sealed dark doors beneath Taj Mahal, ancient locked wooden gates, torch light, 3d render",
          "voiceover_urdu": "کہا جاتا ہے کہ تاج محل کے نیچے بائیس ایسے خفیہ کمرے ہیں جنہیں حکومت نے دہائیوں سے مستقل طور پر بند کر رکھا ہے۔"
        }},
        {{
          "scene_num": 3,
          "image_prompt": "Intricate architectural details of Taj Mahal minarets leaning slightly outward, dramatic historical sunset, cinematic shot",
          "voiceover_urdu": "ان کے چاروں مینار سیدھے نہیں بلکہ باہر کی طرف جھکے ہوئے ہیں، تاکہ زلزلے کی صورت میں یہ مرکزی گنبد پر نہ گریں۔"
        }},
        {{
          "scene_num": 4,
          "image_prompt": "Yamuna river drying behind Taj Mahal with ancient wooden foundation exposed, dark moody atmosphere, hyper realistic",
          "voiceover_urdu": "اس عمارت کی بنیاد لکڑی کے تختوں پر رکھی گئی ہے، جنہیں مضبوط رہنے کے لیے دریائے جمنا کی نمی کی ضرورت ہوتی ہے۔"
        }},
        {{
          "scene_num": 5,
          "image_prompt": "Golden sunrise over majestic Taj Mahal reflection in water pool, breathtaking photorealistic visual, 8k",
          "voiceover_urdu": "دن کے مختلف اوقات میں اس کا رنگ بدلتا ہے، صبح گلابی، شام کو دودھیا سفید اور چاندنی رات میں سنہرا دکھائی دیتا ہے۔"
        }},
        {{
          "scene_num": 6,
          "image_prompt": "Dramatic cinematic wide angle of Taj Mahal under starlit night sky, epic historical wonder, ultra hd",
          "voiceover_urdu": "یہ صرف محبت کی نشانی نہیں بلکہ تاریخ کا ایک ایسا شاہکار ہے جس کے راز آج بھی انسانی عقل کو حیران کر دیتے ہیں۔ مزید دلچسپ حقائق کے لیے فالو کریں۔"
        }}
      ]
    }}
    """
    if GEMINI_KEY:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
            resp = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=15)
            if resp.status_code == 200:
                raw = resp.json()['candidates'][0]['content']['parts'][0]['text']
                clean = re.sub(r'```json\s*|\s*```', '', raw).strip()
                return json.loads(clean)
        except Exception as e:
            print(f"Gemini error: {e}")

    # Fallback Default 6-Scene Urdu Plan
    return {
        "scenes": [
            {"scene_num": 1, "image_prompt": "Taj Mahal midnight mysterious dark lighting cinematic 8k", "voiceover_urdu": "تاج محل کے بارے میں آپ جو کچھ جانتے ہیں، کیا وہ مکمل سچ ہے؟ یا اس کے پیچھے کوئی گہرا راز چھپا ہے؟"},
            {"scene_num": 2, "image_prompt": "Ancient secret underground locked doors below Taj Mahal torchlight 3d", "voiceover_urdu": "کہا جاتا ہے کہ اس عمارت کے نیچے بائیس ایسے خفیہ تہہ خانے ہیں جن کے دروازے کبھی نہیں کھولے گئے۔"},
            {"scene_num": 3, "image_prompt": "Taj Mahal minarets architectural marvel sunset cinematic", "voiceover_urdu": "اس کے چاروں مینار باہر کی طرف جھکے ہوئے بنائے گئے ہیں تاکہ زلزلے میں عمارت محفوظ رہے۔"},
            {"scene_num": 4, "image_prompt": "Yamuna river bank and timber foundation Taj Mahal dramatic", "voiceover_urdu": "اس کی مضبوطی کا اصل راز لکڑی کی وہ بنیادیں ہیں جنہیں دریائے جمنا کے پانی سے نمی ملتی ہے۔"},
            {"scene_num": 5, "image_prompt": "Taj Mahal reflection in water pool changing colors photorealistic", "voiceover_urdu": "دن کے مختلف پہروں میں اس کا سنگ مرمر اپنے رنگ بدلتا ہوا دکھائی دیتا ہے۔"},
            {"scene_num": 6, "image_prompt": "Taj Mahal epic grand night view stars cinematic 8k", "voiceover_urdu": "تاج محل تاریخ کا وہ عجوبہ ہے جس کے راز آج بھی زندہ ہیں۔ مزید ویڈیوز کے لیے سبسکرائب کریں۔"}
        ]
    }

def download_images(scenes):
    image_files = []
    headers = {"User-Agent": "Mozilla/5.0"}
    for i, sc in enumerate(scenes):
        fn = f"scene_{i}.jpg"
        prompt = sc.get("image_prompt", f"Taj Mahal cinematic historical scene {i}")
        seed = random.randint(1000, 999999)
        url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}?width=1344&height=756&nologo=true&seed={seed}"
        
        success = False
        for attempt in range(3):
            try:
                print(f"Downloading Image {i+1} (Attempt {attempt+1})...")
                
