import requests

SERVER_URL = "http://localhost:8000/render"

payload = {
    "project_name": "demo_rally_cartoon",
    "resolution": "1920x1080",
    "fps": 24,
    "scenes": [
        {
            "text": "শুনুন সবাই! আজকের এই সমাবেশে আমরা সবাই একসাথে আওয়াজ তুলব!",
            "voice": "bn_male",
            "emotion": "shout",
            "bg_image": "street_bg.png",
            "char_image": "hero_char.png",
            "camera_effect": "zoom_in",
            "char_motion": "talk_bounce",
            "bg_sfx": "crowd_rally.wav",
            "sfx_volume": 0.35
        },
        {
            "text": "কিন্তু ধীরে কথা বলো, কেউ যেন আমাদের পরিকল্পনা না জেনে ফেলে।",
            "voice": "bn_female",
            "emotion": "whisper",
            "bg_image": "street_bg.png",
            "char_image": "hero_char.png",
            "camera_effect": "zoom_out",
            "char_motion": "float",
            "bg_sfx": None
        }
    ]
}

print("Sending animation request to server...")
res = requests.post(SERVER_URL, json=payload, timeout=300)
print("Response:", res.json())
