"""
Gemini 关键词提取 ML 后端

从任务中的文本内容调用 Google Gemini API 自动提取关键词，并作为 Label Studio
的 Choices（多选标签）预测返回，用于预标注。
"""
import json
import logging
import os
import re
import time
from typing import List, Dict, Optional, Any

from label_studio_ml.model import LabelStudioMLBase
from label_studio_ml.response import ModelResponse
from label_studio_sdk.label_interface.objects import PredictionValue

logger = logging.getLogger(__name__)

# 优先使用新版 google-genai，若无则回退到 google-generativeai
try:
    from google import genai
    _GENAI_NEW = True
except ImportError:
    _GENAI_NEW = False
    try:
        import google.generativeai as genai_legacy
    except ImportError:
        genai_legacy = None


def _extract_keywords_with_genai_new(text: str, candidate_labels: Optional[List[str]], api_key: str, model_name: str) -> List[str]:
    """使用 google-genai (新 SDK) 调用 Gemini 提取关键词。遇 429 时自动等待后重试一次。"""
    client = genai.Client(api_key=api_key)
    if candidate_labels:
        labels_str = "、".join(candidate_labels)
        prompt = f"""你是一个关键词提取助手。请从下面这段文字中提取最相关的关键词/标签。

可选标签（只能从以下列表中选择，多选，用逗号分隔返回）：{labels_str}

文本：
{text}

请只输出选中的标签，多个标签用英文逗号分隔，不要其他解释。"""
    else:
        prompt = f"""你是一个关键词提取助手。请从下面这段文字中提取 3-10 个关键词或短语，用英文逗号分隔，不要其他解释。

文本：
{text}"""

    last_err = None
    for attempt in range(2):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            raw = (response.text or "").strip()
            return _parse_keyword_response(raw, candidate_labels)
        except Exception as e:
            last_err = e
            err_str = str(e)
            # 429 配额/限流：等待后重试一次
            if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "quota" in err_str.lower():
                if attempt == 0:
                    wait = 60
                    logger.warning("Gemini 返回 429 配额限制，%s 秒后重试一次…", wait)
                    time.sleep(wait)
                else:
                    raise
            else:
                raise
    raise last_err


def _extract_keywords_with_genai_legacy(text: str, candidate_labels: Optional[List[str]], api_key: str, model_name: str) -> List[str]:
    """使用 google-generativeai (旧 SDK) 调用 Gemini 提取关键词。"""
    genai_legacy.configure(api_key=api_key)
    model = genai_legacy.GenerativeModel(model_name)
    if candidate_labels:
        labels_str = "、".join(candidate_labels)
        prompt = f"""你是一个关键词提取助手。请从下面这段文字中提取最相关的关键词/标签。

可选标签（只能从以下列表中选择，多选，用逗号分隔返回）：{labels_str}

文本：
{text}

请只输出选中的标签，多个标签用英文逗号分隔，不要其他解释。"""
    else:
        prompt = f"""你是一个关键词提取助手。请从下面这段文字中提取 3-10 个关键词或短语，用英文逗号分隔，不要其他解释。

文本：
{text}"""

    response = model.generate_content(prompt)
    raw = (response.text or "").strip()
    return _parse_keyword_response(raw, candidate_labels)


def _parse_keyword_response(raw: str, candidate_labels: Optional[List[str]]) -> List[str]:
    """解析模型返回的字符串为关键词列表，并与候选标签做模糊匹配。"""
    if not raw:
        return []
    # 按逗号、顿号、分号、换行分割
    parts = re.split(r"[,，、;\n]+", raw)
    keywords = [p.strip() for p in parts if p.strip()]
    if not candidate_labels:
        return keywords[:15]
    # 与候选标签匹配：先精确匹配，再忽略大小写，再包含关系
    candidate_set = {c for c in candidate_labels}
    candidate_lower = {c.lower(): c for c in candidate_labels}
    matched = []
    for kw in keywords:
        if kw in candidate_set and kw not in matched:
            matched.append(kw)
            continue
        low = kw.lower()
        if low in candidate_lower and candidate_lower[low] not in matched:
            matched.append(candidate_lower[low])
            continue
        for cand in candidate_labels:
            if cand in matched:
                continue
            if cand.lower() == low or cand in kw or kw in cand:
                matched.append(cand)
                break
    return matched


def extract_keywords_gemini(
    text: str,
    candidate_labels: Optional[List[str]],
    api_key: str,
    model_name: str = "gemini-2.0-flash",
) -> List[str]:
    """统一入口：调用 Gemini 提取关键词。"""
    if _GENAI_NEW:
        return _extract_keywords_with_genai_new(text, candidate_labels, api_key, model_name)
    if genai_legacy is not None:
        return _extract_keywords_with_genai_legacy(text, candidate_labels, api_key, model_name)
    raise RuntimeError("请安装 Gemini SDK: pip install google-genai 或 pip install google-generativeai")


class GeminiKeywords(LabelStudioMLBase):
    """
    使用 Google Gemini 从文本中自动提取关键词，并作为 Choices（多选）预测返回。
    支持 Pre-annotation：打开标注页或批量预测时自动带出建议标签。
    """

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    # 可选：若配置中无 Choices 则尝试从 Taxonomy 取建议（本示例仅实现 Choices）
    SUPPORTED_INPUTS = ("Text", "HyperText")

    def setup(self):
        self.set("model_version", f"{self.__class__.__name__}-v0.0.1")

    def _get_text_from_task(self, data: Dict, value_key: str) -> Optional[str]:
        """从 task data 中取出文本。"""
        text = data.get(value_key)
        if text is None:
            return None
        if isinstance(text, list):
            text = " ".join(str(t) for t in text)
        return (text or "").strip()

    def predict(self, tasks: List[Dict], context: Optional[Dict] = None, **kwargs) -> ModelResponse:
        """
        对每个 task 的文本调用 Gemini 提取关键词，并转换为 Label Studio Choices 预测。
        要求标注配置中存在 <Choices name="..." toName="text" choice="multiple"> 和 <Text name="text" .../>。
        """
        if not self.GEMINI_API_KEY:
            logger.warning("GEMINI_API_KEY 未设置，跳过预测")
            return ModelResponse(predictions=[])

        try:
            from_name, to_name, value_key = self.label_interface.get_first_tag_occurence("Choices", "Text")
        except Exception as e:
            logger.warning("未找到 Choices + Text 配置: %s", e)
            return ModelResponse(predictions=[])

        tag = self.label_interface.get_tag(from_name)
        candidate_labels = list(tag.labels) if tag and getattr(tag, "labels", None) else []
        predictions = []

        for task in tasks:
            task_data = self.preload_task_data(task, task.get("data") or {})
            text = self._get_text_from_task(task_data, value_key)
            if not text:
                predictions.append(PredictionValue(result=[], score=0.0, model_version=self.get("model_version")))
                continue

            try:
                keywords = extract_keywords_gemini(
                    text,
                    candidate_labels=candidate_labels if candidate_labels else None,
                    api_key=self.GEMINI_API_KEY,
                    model_name=self.GEMINI_MODEL,
                )
            except Exception as e:
                logger.exception("Gemini 调用失败: %s", e)
                predictions.append(PredictionValue(result=[], score=0.0, model_version=self.get("model_version")))
                continue

            # 若配置有候选标签，只保留在候选中的；无候选时无法映射到 Choices
            if candidate_labels:
                choices = [k for k in keywords if k in candidate_labels]
                region = tag.label(choices)
                pv = PredictionValue(
                    result=[region],
                    score=min(1.0, 0.5 + 0.1 * len(choices)),
                    model_version=self.get("model_version"),
                )
            else:
                pv = PredictionValue(result=[], score=0.0, model_version=self.get("model_version"))

            predictions.append(pv)

        return ModelResponse(predictions=predictions)
