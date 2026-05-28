import os
import subprocess
import threading
from typing import Optional
from faster_whisper import WhisperModel
from openai import OpenAI
from loguru import logger
from fastapi.concurrency import run_in_threadpool
from app.core.config import settings
import imageio_ffmpeg

class AudioService:
    _instance = None
    _model = None
    _openai_client = None
    _siliconflow_client = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(AudioService, cls).__new__(cls)
        return cls._instance

    def _get_openai_client(self):
        if self._openai_client is None:
            key = settings.openai_api_key
            if not key:
                logger.error("OPENAI_API_KEY 为空")
            self._openai_client = OpenAI(
                api_key=settings.openai_api_key,
                base_url=settings.openai_base_url
            )
        return self._openai_client

    def _get_siliconflow_client(self):
        if self._siliconflow_client is None:
            key = settings.siliconflow_api_key
            logger.info(f"创建 SiliconFlow 客户端 (Key: {key[:8]}...)")
            self._siliconflow_client = OpenAI(
                api_key=key,
                base_url="https://api.siliconflow.cn/v1"
            )
        return self._siliconflow_client

    def _init_model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    model_size = settings.whisper_model_size
                    logger.info(f"加载本地模型: {model_size}")
                    self._model = WhisperModel(model_size, device="cpu", compute_type="int8")
        return self._model

    async def transcribe(self, file_path: str) -> dict:
        """返回 {"text": str, "rms_db": float}"""
        if not file_path or not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
            logger.warning(f"音频文件不存在或为空: {file_path}")
            return {"text": "", "rms_db": -100.0}

        provider = settings.asr_provider
        logger.info(f"ASR 任务开始, Provider: {provider}")

        # 先检测音频能量
        rms_db = await run_in_threadpool(self._detect_silence, file_path)
        logger.info(f"音频 RMS 能量: {rms_db:.1f} dB")

        # 静音/无有效语音短路快速返回：如果是静音（RMS < -35dB），立即返回空文本，免去任何 API 或本地加载开销！
        if rms_db < -35.0:
            logger.warning(f"音频能量过低 ({rms_db:.1f} dB)，判定为静音/无有效语音")
            return {"text": "", "rms_db": rms_db}

        if provider == "siliconflow":
            if not settings.siliconflow_api_key:
                logger.warning("SiliconFlow API Key 未配置，回落至本地模型")
                return {"text": await self._transcribe_local(file_path, rms_db), "rms_db": rms_db}
            text = await self._transcribe_siliconflow(file_path)
            return {"text": text, "rms_db": rms_db}
        elif provider == "openai":
            if not settings.openai_api_key:
                logger.warning("OpenAI API Key 未配置，回落至本地模型")
                return {"text": await self._transcribe_local(file_path, rms_db), "rms_db": rms_db}
            text = await self._transcribe_openai(file_path)
            return {"text": text, "rms_db": rms_db}
        else:
            text = await self._transcribe_local(file_path, rms_db)
            return {"text": text, "rms_db": rms_db}

    async def _transcribe_siliconflow(self, file_path: str) -> str:
        """SiliconFlow ASR 流程，支持多模型自动回退"""
        wav_path = file_path + ".wav"
        try:
            # 1. 强制转码并修复时间戳，同时放大音量
            def _convert():
                ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
                cmd = [
                    ffmpeg_exe, "-y", "-fflags", "+genpts", "-i", file_path,
                    "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", "-filter:a", "volume=2.0",
                    wav_path
                ]
                subprocess.run(cmd, check=True, capture_output=True)

                vol_cmd = [ffmpeg_exe, "-i", wav_path, "-af", "volumedetect", "-f", "null", "-"]
                vol_proc = subprocess.run(vol_cmd, capture_output=True)
                stderr_str = vol_proc.stderr.decode("utf-8", errors="ignore") if vol_proc.stderr else ""
                if "max_volume:" in stderr_str:
                    vol_info = [line for line in stderr_str.split("\n") if "max_volume:" in line]
                    logger.info(f"修复后音量检测: {vol_info[0].strip() if vol_info else '未知'}")

                return os.path.getsize(wav_path)

            size = await run_in_threadpool(_convert)
            logger.info(f"修复并转码完成 (WAV): {size} bytes")

            # 2. 调用 API，多模型依次尝试
            client = self._get_siliconflow_client()
            models_to_try = [
                settings.siliconflow_asr_model,
                "FunAudioLLM/SenseVoiceSmall",
                "iic/SenseVoiceSmall",
                "whisper-1",
            ]
            # 去重保持顺序
            seen = set()
            models_to_try = [m for m in models_to_try if not (m in seen or seen.add(m))]

            for model_name in models_to_try:
                try:
                    def _do_call():
                        with open(wav_path, "rb") as f:
                            return client.audio.transcriptions.create(
                                model=model_name,
                                file=f,
                                response_format="json"
                            )

                    result = await run_in_threadpool(_do_call)
                    text = getattr(result, 'text', "").strip()
                    logger.info(f"SiliconFlow 模型 [{model_name}] 识别结果: '{text}' (长度: {len(text)})")

                    if text:
                        return text
                    else:
                        logger.warning(f"模型 [{model_name}] 返回为空，尝试下一个...")
                except Exception as model_err:
                    logger.warning(f"模型 [{model_name}] 调用失败: {model_err}")

            # 所有云端模型均失败，回退本地
            logger.warning("所有云端模型均返回空或失败，回退本地识别...")
            return await self._transcribe_local(file_path)

        except Exception as e:
            logger.error(f"SiliconFlow 异常: {e}")
            return await self._transcribe_local(file_path)
        finally:
            if os.path.exists(wav_path): os.remove(wav_path)

    async def _transcribe_openai(self, file_path: str) -> str:
        try:
            client = self._get_openai_client()
            def _do_call():
                with open(file_path, "rb") as f:
                    return client.audio.transcriptions.create(model="whisper-1", file=f)
            result = await run_in_threadpool(_do_call)
            return result.text.strip()
        except Exception as e:
            logger.error(f"OpenAI 异常: {e}")
            return await self._transcribe_local(file_path)

    async def _transcribe_local(self, file_path: str, rms_db: float = None) -> str:
        try:
            if rms_db is None:
                rms_db = await run_in_threadpool(self._detect_silence, file_path)
                logger.info(f"音频 RMS 能量: {rms_db:.1f} dB")

            if rms_db < -35:
                logger.warning(f"音频能量过低 ({rms_db:.1f} dB)，判定为静音/无有效语音")
                return ""

            model = await run_in_threadpool(self._init_model)
            def _do_transcribe():
                segments, info = model.transcribe(file_path, beam_size=5, vad_filter=True, language="zh")
                text = "".join([s.text for s in segments]).strip()
                return text, info

            text, info = await run_in_threadpool(_do_transcribe)
            logger.info(
                f"本地 Whisper 识别结果: '{text}' (长度: {len(text)}, "
                f"语言: {info.language}, 概率: {info.language_probability:.2f})"
            )
            return text
        except Exception as e:
            logger.error(f"本地 Whisper 异常: {e}")
            return ""

    @staticmethod
    def _detect_silence(file_path: str) -> float:
        """检测音频文件的 RMS 能量 (dB)，用于判断是否静音"""
        try:
            import numpy as np
            import wave
            with wave.open(file_path, 'rb') as wf:
                frames = wf.readframes(wf.getnframes())
                dtype = np.int16 if wf.getsampwidth() == 2 else np.int8
                data = np.frombuffer(frames, dtype=dtype).astype(np.float32)
                rms = np.sqrt(np.mean(data ** 2))
                if rms < 1e-10:
                    return -100.0
                return float(20 * np.log10(rms / 32768.0))
        except (wave.Error, Exception):
            # 非 WAV 文件，用 ffmpeg volumedetect 获取平均音量
            try:
                ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
                cmd = [ffmpeg_exe, "-i", file_path, "-af", "volumedetect", "-f", "null", "-"]
                proc = subprocess.run(cmd, capture_output=True)
                stderr_str = proc.stderr.decode("utf-8", errors="ignore") if proc.stderr else ""
                for line in stderr_str.split("\n"):
                    if "mean_volume:" in line:
                        return float(line.split("mean_volume:")[1].strip().split()[0])
            except Exception:
                pass
            return 0.0  # 无法检测时放行

audio_service = AudioService()
