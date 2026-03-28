"""
영상 합성기
문제 3개 × (문제 1초 → 카운트다운 5초 → 해설 5초) + 아웃트로 3초
총 약 38초
"""

import subprocess
import tempfile
from pathlib import Path
from PIL import Image

from video.renderer import (
    make_question_frame,
    make_countdown_frame,
    make_explanation_frame,
    make_transition_frame,
    make_outro_frame,
)
from video.sound import make_track_for_video

FPS = 30

DURATION = {
    "question":    1,
    "countdown":   5,
    "explanation": 5,
    "transition":  1,
    "outro":       3,
}


def frames_for(img: Image.Image, seconds: float) -> list[Image.Image]:
    return [img] * int(seconds * FPS)


def save_frames(frames: list[Image.Image], tmpdir: Path):
    for i, img in enumerate(frames):
        img.save(tmpdir / f"{i+1:05d}.png")


def build_video(questions: list[dict], output_path: str) -> Path:
    assert len(questions) == 3, "문제는 정확히 3개여야 합니다"

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        frames = []
        total = len(questions)

        for idx, q in enumerate(questions):
            q_num = idx + 1
            print(f"  [{q_num}/3] Q{q_num} 렌더링 중... (난이도: {q.get('level', '중')})")

            # 문제 1초
            frames += frames_for(make_question_frame(q, q_num), DURATION["question"])

            # 카운트다운 5초 (1초씩)
            for count in range(5, 0, -1):
                frames += frames_for(make_countdown_frame(q, q_num, count), 1)

            # 해설 5초
            frames += frames_for(make_explanation_frame(q, q_num), DURATION["explanation"])

            # 전환 (마지막 문제 제외)
            if q_num < total:
                frames += frames_for(make_transition_frame(q_num + 1, total), DURATION["transition"])

        # 아웃트로
        frames += frames_for(make_outro_frame(), DURATION["outro"])

        total_sec = (
            total * (DURATION["question"] + DURATION["countdown"] + DURATION["explanation"])
            + (total - 1) * DURATION["transition"]
            + DURATION["outro"]
        )

        print(f"\n  총 {len(frames)}프레임 ({total_sec}초) → 저장 중...")
        save_frames(frames, tmpdir)

        # 오디오 생성
        audio_path = str(tmpdir / "audio.wav")
        print("  오디오 생성 중...")
        make_track_for_video(questions, DURATION, audio_path)

        # 무음 영상 생성
        silent_path = str(tmpdir / "silent.mp4")
        cmd_video = [
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-i", str(tmpdir / "%05d.png"),
            "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,"
                   "pad=1080:1920:(ow-iw)/2:(oh-ih)/2",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            silent_path,
        ]
        result = subprocess.run(cmd_video, capture_output=True, text=True)
        if result.returncode != 0:
            print(result.stderr[-1000:])
            raise RuntimeError("FFmpeg 영상 생성 실패")

        # 영상 + 오디오 합치기
        print("  영상 + 오디오 합치는 중...")
        cmd_merge = [
            "ffmpeg", "-y",
            "-i", silent_path,
            "-i", audio_path,
            "-c:v", "copy",
            "-c:a", "aac",
            "-shortest",
            str(output_path),
        ]
        result = subprocess.run(cmd_merge, capture_output=True, text=True)
        if result.returncode != 0:
            print(result.stderr[-1000:])
            raise RuntimeError("FFmpeg 합치기 실패")

    print(f"\n영상 완성: {output_path}")
    return output_path


if __name__ == "__main__":
    from datetime import datetime

    questions = [
        {
            "level": "하",
            "sentence": "Please _____ the form and return it by Friday.",
            "choices": {"A": "complete", "B": "completed", "C": "completing", "D": "completion"},
            "answer": "A",
            "explanation_full": "정답은 A, complete예요. Please 뒤에는 동사원형이 와야 합니다. B는 과거형, C는 동명사, D는 명사로 모두 부적절해요.",
            "explanation_short": "Please + 동사원형 → 명령문 공식",
        },
        {
            "level": "중",
            "sentence": "The report must be submitted _____ Friday at the latest.",
            "choices": {"A": "until", "B": "by", "C": "before", "D": "within"},
            "answer": "B",
            "explanation_full": "정답은 B, by예요. 'by Friday'는 금요일까지의 마감 기한을 나타냅니다. 'until'은 그 시점까지 동작이 계속될 때 쓰여서 여기엔 어울리지 않아요.",
            "explanation_short": "be pp 사이 → 부사자리",
        },
        {
            "level": "상",
            "sentence": "_____ the project was delayed, the team managed to meet the deadline.",
            "choices": {"A": "Despite", "B": "Although", "C": "However", "D": "Therefore"},
            "answer": "B",
            "explanation_full": "정답은 B, Although예요. 뒤에 완전한 절이 오므로 접속사가 필요합니다. Despite는 전치사라 명사구와 쓰이고, However와 Therefore는 부사예요.",
            "explanation_short": "빈칸 뒤 완전한 절 → 접속사만 가능",
        },
    ]

    date_str = datetime.now().strftime("%Y%m%d")
    build_video(questions, f"output/toeic_shorts_{date_str}.mp4")
