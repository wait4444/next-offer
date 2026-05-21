import os
import uuid
import aiofiles
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from loguru import logger

from app.core.security import get_current_user_id
from app.services.audio_service import audio_service

router = APIRouter(prefix="/audio", tags=["音频处理"])

@router.post("/transcribe", summary="语音转文字")
async def transcribe_audio(
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user_id)
):
    """
    接收音频文件并返回转录后的文本
    """
    # 临时保存文件
    temp_dir = "temp_audio"
    os.makedirs(temp_dir, exist_ok=True)
    
    file_ext = os.path.splitext(file.filename)[1]
    temp_filename = f"{uuid.uuid4()}{file_ext}"
    temp_path = os.path.join(temp_dir, temp_filename)
    
    try:
        async with aiofiles.open(temp_path, 'wb') as out_file:
            content = await file.read()
            if len(content) == 0:
                raise ValueError("音频文件为空")
            await out_file.write(content)
        
        # 检查文件大小
        file_size = os.path.getsize(temp_path)
        logger.info(f"收到待转录音频: {file.filename}, 大小: {file_size} bytes")
        
        if file_size < 1000:
            logger.warning(f"音频文件过小 ({file_size} bytes)，可能录制失败")
            return {"text": ""}

        # 调用转录服务
        result = await audio_service.transcribe(temp_path)
        text = result["text"] if isinstance(result, dict) else result
        rms_db = result.get("rms_db", 0) if isinstance(result, dict) else 0

        if not text:
            logger.warning(f"转录结果为空 (RMS: {rms_db:.1f} dB)")
            return {
                "text": "",
                "rms_db": round(rms_db, 1),
                "hint": f"未检测到语音 (音量: {rms_db:.0f} dB)，请检查麦克风是否正常工作，或尝试切换录音设备"
            }

        return {"text": text, "rms_db": round(rms_db, 1)}
    
    except Exception as e:
        logger.error(f"语音转文字失败: {e}")
        detail = str(e)
        if "timeout" in detail.lower():
            detail = "模型下载超时，请检查网络连接或稍后再试"
        elif "connection" in detail.lower():
            detail = "无法连接到模型仓库，请检查网络"
        raise HTTPException(status_code=500, detail=f"语音处理失败: {detail}")
    
    finally:
        # 清理临时文件
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except:
                pass
