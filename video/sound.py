"""
sound.py — 효과음 생성
째깍 (카운트다운 매 초) + 띵 (정답 공개) → 타임라인에 맞춘 wav 파일
"""

import numpy as np
import wave
import struct
from pathlib import Path

SAMPLE_RATE = 44100


def _sine(freq: float, duration: float, volume: float = 0.5) -> np.ndarray:
    """순수 사인파 생성"""
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration), endpoint=False)
    return (np.sin(2 * np.pi * freq * t) * volume * 32767).astype(np.int16)


def _fade(samples: np.ndarray, fade_samples: int = 200) -> np.ndarray:
    """앞뒤 페이드로 클릭 노이즈 제거"""
    s = samples.copy()
    fade = np.linspace(0, 1, min(fade_samples, len(s)))
    s[:len(fade)] = (s[:len(fade)] * fade).astype(np.int16)
    s[-len(fade):] = (s[-len(fade):] * fade[::-1]).astype(np.int16)
    return s


def make_tick() -> np.ndarray:
    """째깍 소리 — 짧고 날카로운 고음 클릭"""
    click  = _fade(_sine(1200, 0.03, 0.6))
    body   = _fade(_sine(800,  0.05, 0.3))
    tail   = np.zeros(int(SAMPLE_RATE * 0.02), dtype=np.int16)
    return np.concatenate([click, body, tail])


def make_ding() -> np.ndarray:
    """띵 소리 — 맑고 여운 있는 벨"""
    t = np.linspace(0, 0.8, int(SAMPLE_RATE * 0.8), endpoint=False)
    # 기본음 + 배음 2개로 풍성하게
    wave1 = np.sin(2 * np.pi * 880 * t) * 0.5
    wave2 = np.sin(2 * np.pi * 1760 * t) * 0.2
    wave3 = np.sin(2 * np.pi * 2640 * t) * 0.1
    combined = (wave1 + wave2 + wave3)
    # 지수 감쇠로 자연스러운 여운
    decay = np.exp(-4 * t)
    samples = (combined * decay * 32767 * 0.7).astype(np.int16)
    return _fade(samples)


def build_audio_track(duration_map: dict, fps: int = 30) -> np.ndarray:
    """
    영상 타임라인에 맞춰 전체 오디오 트랙 생성

    duration_map 예시 (문제 3개):
    {
        "q1_question":    1,   # 초
        "q1_countdown":   5,
        "q1_explanation": 5,
        "transition":     1,
        "q2_question":    1,
        ...
        "outro":          3,
    }
    """
    total_sec = sum(duration_map.values())
    track = np.zeros(int(SAMPLE_RATE * total_sec), dtype=np.int16)

    tick = make_tick()
    ding = make_ding()

    def place(sound: np.ndarray, at_sec: float):
        start = int(SAMPLE_RATE * at_sec)
        end   = min(start + len(sound), len(track))
        chunk = sound[:end - start]
        track[start:end] = np.clip(
            track[start:end].astype(np.int32) + chunk.astype(np.int32),
            -32767, 32767
        ).astype(np.int16)

    cursor = 0.0
    for key, sec in duration_map.items():
        if "countdown" in key:
            # 매 초 째깍
            for i in range(int(sec)):
                place(tick, cursor + i)
        elif "explanation" in key:
            # 정답 공개 순간 띵
            place(ding, cursor)
        cursor += sec

    return track


def save_wav(samples: np.ndarray, path: str):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SAMPLE_RATE)
        f.writeframes(struct.pack(f"<{len(samples)}h", *samples))


def make_track_for_video(questions: list[dict], durations: dict, output_path: str) -> str:
    """
    composer.py에서 호출하는 메인 함수
    questions 개수와 durations에 맞춰 오디오 트랙 생성 후 wav 저장
    """
    duration_map = {}
    total = len(questions)

    for i in range(total):
        q_num = i + 1
        duration_map[f"q{q_num}_question"]    = durations["question"]
        duration_map[f"q{q_num}_countdown"]   = durations["countdown"]
        duration_map[f"q{q_num}_explanation"] = durations["explanation"]
        if q_num < total:
            duration_map[f"q{q_num}_transition"] = durations["transition"]

    duration_map["outro"] = durations["outro"]

    track = build_audio_track(duration_map)
    save_wav(track, output_path)
    return output_path


if __name__ == "__main__":
    # 테스트
    from video.composer import DURATION
    dummy = [{}, {}, {}]
    make_track_for_video(dummy, DURATION, "output/test_audio.wav")
    print("오디오 생성 완료: output/test_audio.wav")
