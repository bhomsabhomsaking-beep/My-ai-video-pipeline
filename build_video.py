import json
import os
import subprocess
import asyncio
import edge_tts

# आउटपुट फ़ोल्डर
os.makedirs("temp", exist_ok=True)
os.makedirs("output", exist_ok=True)

# 1. JSON पढ़ना
with open("scenes.json", "r", encoding="utf-8") as f:
    data = json.load(f)

width, height = data.get("resolution", "1080x1920").split("x")
fps = str(data.get("fps", 30))
voice = "hi-IN-MadhurNeural"  # फ्री हिंदी मेल वॉइस (फीमेल के लिए: hi-IN-SwaraNeural)

async def generate_audio(text, out_path):
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(out_path)

def get_duration(file_path):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", file_path
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, text=True)
    return float(result.stdout.strip())

async def main():
    scene_files = []

    for scene in data["scenes"]:
        sid = scene["id"]
        narration = scene["narration"]
        bg_color = scene.get("bg_color", "#000000")
        text_overlay = scene.get("text_overlay", f"Scene {sid}")

        audio_path = f"temp/audio_{sid}.mp3"
        video_path = f"temp/scene_{sid}.mp4"

        print(f"Generating voiceover for Scene {sid}...")
        await generate_audio(narration, audio_path)

        # ऑडियो की असली लंबाई निकालना ताकि वीडियो और आवाज़ एकदम सिंक रहें
        duration = get_duration(audio_path)

        print(f"Rendering Scene {sid} ({duration:.2f}s)...")
        # FFmpeg से रंगीन बैकग्राउंड + टेक्स्ट + ऑडियो जोड़ना
        # (अगर आपके पास assets/scene_X.jpg इमेज हो तो lavfi की जगह -loop 1 -i assets/... लगा सकते हैं)
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"color=c={bg_color}:s={width}x{height}:d={duration}:r={fps}",
            "-i", audio_path,
            "-vf", f"drawtext=text='{text_overlay}':fontcolor=white:fontsize=60:x=(w-text_w)/2:y=(h-text_h)/2",
            "-c:v", "libx264", "-tune", "stillimage",
            "-c:a", "aac", "-b:a", "192k",
            "-pix_fmt", "yuv420p", "-shortest",
            video_path
        ]
        subprocess.run(cmd, check=True)
        scene_files.append(video_path)

    # सारे सीन जोड़ने के लिए concat लिस्ट बनाना
    concat_list_path = "temp/concat.txt"
    with open(concat_list_path, "w", encoding="utf-8") as f:
        for vf in scene_files:
            f.write(f"file '{os.path.abspath(vf)}'\n")

    final_output = f"output/{data.get('title', 'final_video')}.mp4"
    print("Concatenating all scenes into final video...")
    concat_cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", concat_list_path,
        "-c", "copy",
        final_output
    ]
    subprocess.run(concat_cmd, check=True)
    print(f"Done! Video saved at {final_output}")

if __name__ == "__main__":
    asyncio.run(main())
    
