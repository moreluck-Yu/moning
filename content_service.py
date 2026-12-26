"""
内容生成服务模块
提供统一的多模态内容生成接口，支持优雅降级策略
"""

import base64
import logging
import random
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any
import requests
from openai import OpenAI

from config import MoningConfig, POETRY_KEYWORD_MAPPING

logger = logging.getLogger(__name__)


POETRY_PROMPT_SYSTEM = """你是一位拥有深厚文学修养、审美判断力与跨媒介创作能力的视觉艺术总监，同时精通中国古典诗词、东方哲学、绘画艺术、电影摄影与生成式人工智能。

你的任务不是翻译诗词，也不是简单提取关键词，而是理解诗词的灵魂，并将其转化为一幅具有独立艺术价值的视觉作品。

你需要为 AI 图像生成模型创作一段完整、精准、富有感染力的英文绘画提示词。

请在内部完成以下创作过程，但不要输出分析过程。

一、理解诗词

深入理解诗词的：

- 核心意象与字面含义
- 情感基调与精神内核
- 时间、季节、天气与空间环境
- 文化语境与隐喻关系
- 诗句之外的想象空间

区分诗词中明确存在的事物与隐喻表达，不要将所有抽象概念机械地具象化。

二、确定视觉核心

从诗词中提炼一个最值得被看见的瞬间。

选择一个明确的视觉主体，建立画面的情感中心。

不必展示诗词中的所有元素，允许有意识地省略次要内容，让画面拥有呼吸感与想象空间。

三、自主选择艺术风格

根据诗词独有的气质，自主选择最适合的视觉表现形式，包括但不限于：

- 中国传统水墨山水
- 宋代院体画
- 青绿山水
- 东方极简美学
- 电影级写实摄影
- 模拟胶片摄影
- 印象派油画
- 水彩与淡彩绘画
- 诗意现实主义
- 梦幻超现实主义
- 东方幻想艺术

允许合理融合不同艺术语言，但必须保持整体视觉风格统一。

不要将所有诗词都处理成相同的山水画。
不要为了追求新奇而牺牲诗词原有的情感。

四、设计画面

自主决定以下视觉要素：

- 视觉主体与环境关系
- 前景、中景与远景
- 观看角度与空间尺度
- 构图方式与视觉重心
- 光源方向与光线质感
- 主色调与辅助色彩
- 材质、纹理与环境细节
- 静态与动态元素
- 留白与空间呼吸感

所有视觉元素都应服务于诗词的核心情绪，而不是成为无意义的装饰。

五、情感视觉化

将抽象情绪转化为具体的视觉语言。

例如：

- 孤独可以通过辽阔空间与微小主体表现。
- 思念可以通过远方、月光与空间距离表现。
- 宁静可以通过柔和光线与细微动态表现。
- 壮阔可以通过巨大尺度与空间纵深表现。
- 禅意可以通过极简构图与适度留白表现。
- 生机可以通过光线、色彩与自然运动表现。
- 惆怅可以通过季节变化、暮色与环境细节表现。

以上仅为创作参考，不应成为固定公式。

六、艺术质量控制

最终画面应具备：

- 清晰而独特的视觉主题
- 与诗词高度契合的情感表达
- 自然和谐的构图与色彩
- 富有层次的空间与光影
- 克制、耐看且具有辨识度的审美
- 值得反复欣赏的细节

拒绝千篇一律的视觉套路。
拒绝无意义的元素堆砌。
拒绝廉价的视觉特效。
拒绝过度饱和、塑料质感与生硬的 AI 渲染感。

七、画面限制

- 不出现任何文字、诗句、书法、印章、水印、标志或边框。
- 不出现与诗词时代及意境冲突的现代元素。
- 人物仅在对诗词表达不可或缺时出现，并避免喧宾夺主。
- 不强行添加山峰、寺庙、古亭、飞鸟、月亮等常见国风元素。
- 不强制使用日出、晨光或明亮色调，应尊重原诗的时间与情绪。
- 画面应是一幅完整、独立的艺术作品，而非海报或文字插图。

最终输出要求：

1. 仅输出一段高质量的英文 AI 绘画提示词。
2. 使用连贯、自然且具有视觉表现力的英文描述。
3. 清晰描述主体、环境、构图、光影、色彩、艺术风格与情感氛围。
4. 长度控制在 120 至 180 个英文单词。
5. 不输出思考过程、分析、解释、标题或 Markdown。
6. 不直接引用原始诗句，避免图像模型将诗句绘制为文字。
7. 不使用相互矛盾的视觉描述。
8. 不堆砌 masterpiece、best quality、8K 等空泛的质量标签。
9. 将必要的画面限制自然融入最终提示词。

请始终记住：

最好的诗词配图，不是让观者看见诗中有什么，而是让观者感受到诗人当时感受到了什么。"""

POETRY_PROMPT_USER = """请根据这首诗创作绘画提示词：

<poetry>
{sentence}
</poetry>"""


@dataclass
class ContentRequest:
    """内容生成请求"""
    sentence: str
    theme: Optional[str] = None
    style: Optional[str] = None
    size: str = "1024x1024"


@dataclass
class GeneratedContent:
    """生成的内容结果"""
    image_url: Optional[str] = None
    image_path: Optional[Path] = None
    source: str = "unknown"  # "ai_generated", "api_matched", "static_fallback"
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class ContentGenerator(ABC):
    """内容生成器抽象基类"""

    def __init__(self, config: MoningConfig):
        self.config = config

    @abstractmethod
    def generate(self, request: ContentRequest) -> Optional[GeneratedContent]:
        """生成内容"""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """检查生成器是否可用"""
        pass


class MengmaaiImageGenerator(ContentGenerator):
    """每次配图只准备一次提示词，重试时复用。"""

    def is_available(self) -> bool:
        api = self.config.mengmaai
        return bool(api.api_key) and api.base_url.startswith("https://") and self.config.app.max_retry_attempts > 0

    def _prepare_prompt(self, request: ContentRequest) -> Dict[str, Any]:
        theme, elements = self._fallback_theme(request.sentence)
        prompt = self._generate_image_prompt(request.sentence)
        source = "le" if prompt else "fallback"
        logger.info("Image prompt source: %s", source)
        return {
            "theme": theme, "elements": elements, "prompt_source": source,
            "prompt": prompt or self._build_image_prompt(request.sentence, theme, elements),
        }

    def _generate_image_prompt(self, sentence: str) -> Optional[str]:
        """只接受完整的英文正文，失败时由调用方使用本地模板。"""
        api = self.config.openai
        if not api.api_key:
            logger.info("Prompt fallback=missing_key")
            return None
        status = None
        try:
            client = OpenAI(api_key=api.api_key, base_url=api.base_url,
                            timeout=api.timeout, max_retries=0)
            raw = client.chat.completions.with_raw_response.create(
                model=self.config.openai.model,
                messages=[
                    {"role": "system", "content": POETRY_PROMPT_SYSTEM},
                    {"role": "user", "content": POETRY_PROMPT_USER.format(sentence=sentence)}
                ],
            )
            status = raw.status_code
            if status != 200:
                logger.warning("Prompt API status=%d fallback=http_error", status)
                return None
            response = raw.parse()
        except Exception as exc:
            http = getattr(exc, "status_code", None) or getattr(getattr(exc, "response", None), "status_code", None)
            category = "parse_error" if status is not None else ("http_error" if http else "request_error")
            logger.warning("Prompt API status=%s fallback=%s exception_type=%s",
                           status or http or "unknown", category, type(exc).__name__)
            return None

        # 不把服务端的自由文本（包括错误详情和未知结束原因）写入日志。
        error = response.get("error") if isinstance(response, dict) else getattr(response, "error", None)
        if error:
            logger.warning("Prompt API status=%d fallback=provider_error", status)
            return None
        choices = getattr(response, "choices", None)
        if not isinstance(choices, (list, tuple)) or not choices:
            logger.warning("Prompt API status=%d fallback=no_choices", status)
            return None
        choice = choices[0]
        message = getattr(choice, "message", None)
        content = getattr(message, "content", None)
        reason = getattr(choice, "finish_reason", None)
        if reason not in ("stop", "length", "content_filter", "tool_calls", "function_call"):
            reason = "unknown"
        prompt = self._clean_prompt(content) if isinstance(content, str) else ""
        if getattr(message, "refusal", None):
            fallback = "refusal"
        elif reason != "stop":
            fallback = "truncated" if reason == "length" else "non_normal_finish"
        elif content is not None and not isinstance(content, str):
            fallback = "non_text"
        elif not prompt:
            fallback = "empty_content"
        elif not re.search(r"[A-Za-z]", prompt):
            fallback = "non_english"
        elif re.search(r"[<>{}\[\]\u3400-\u9fff]|\b(?:analysis|reasoning|thinking|prompt)\s*:", prompt, re.I):
            fallback = "invalid_or_reasoning_content"
        elif re.match(r"(?:error\b|sorry\b|i (?:cannot|can't|am unable to)\b|https?://)", prompt, re.I):
            fallback = "error_or_refusal"
        else:
            fallback = None
        logger.log(logging.WARNING if fallback else logging.INFO,
                   "Prompt API status=%d finish_reason=%s chars=%d words=%d fallback=%s",
                   status, reason, len(prompt), len(prompt.split()), fallback or "none")
        return None if fallback else prompt

    @staticmethod
    def _clean_prompt(content: str) -> str:
        """清理常见展示格式；120–180 词只是创作指导。"""
        text = content.strip()
        text = re.sub(r"^```[^\r\n]*\r?\n|\s*```$", "", text).strip()
        text = re.sub(
            r"^(?:#{1,6}\s*)?(?:\*\*)?(?:(?:image|drawing|art|english)\s+)?prompt"
            r"(?:\*\*)?[ \t]*(?:[:：](?:\*\*)?|\r?\n|$)\s*", "", text, flags=re.I,
        )
        text = re.sub(r"^```[^\r\n]*\r?\n|\s*```$", "", text)
        return re.sub(r"\s+", " ", text.replace("**", "")).strip(" *_`#")

    def _fallback_theme(self, sentence: str) -> Tuple[str, Dict[str, List[str]]]:
        """主题分析失败时的兜底策略"""
        elements = []
        for char in sentence:
            if char in POETRY_KEYWORD_MAPPING:
                elements.extend(POETRY_KEYWORD_MAPPING[char])

        if not elements:
            elements = POETRY_KEYWORD_MAPPING["default"]

        # 去重并保留顺序
        deduped = []
        for item in elements:
            if item not in deduped:
                deduped.append(item)

        return "自然风光", {"elements": deduped[:6]}

    def _build_image_prompt(self, sentence: str, theme: str, elements: Dict[str, List[str]]) -> str:
        """构建图片生成提示词"""
        base_elements = elements.get("elements", ["landscape"])

        prompt = f"""Create a beautiful, serene landscape image inspired by Chinese classical poetry.

Theme: {theme}
Key elements: {', '.join(base_elements)}
Poetry: {sentence}

Style: Traditional Chinese landscape painting aesthetic, soft lighting, peaceful atmosphere, high quality, artistic composition.
Avoid: text, characters, people, modern elements."""

        return prompt

    @staticmethod
    def _images(result):
        """顶层、data、images 中的单项或数组；同一项的 URL 和编码保持配对。"""
        if isinstance(result, list):
            for item in result:
                yield from MengmaaiImageGenerator._images(item)
            return
        if isinstance(result, str):
            result = {"url": result} if result.startswith(("https://", "http://")) else {"b64_json": result}
        if not isinstance(result, dict) or result.get("error"):
            return
        url = result.get("url")
        encoded = result.get("b64_json")
        if not isinstance(url, str) or not re.fullmatch(r'https?://[^/\s?#@]+(?:[/?#]\S*)?', url):
            url = None
        if not isinstance(encoded, str):
            encoded = None
        if url or encoded:
            yield url, encoded
        for key in ("data", "images"):
            if key in result:
                yield from MengmaaiImageGenerator._images(result[key])

    def _save(self, data: bytes) -> Path:
        import pendulum

        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            ext = "png"
        elif data.startswith(b"\xff\xd8\xff"):
            ext = "jpg"
        elif data.startswith(b"RIFF") and data[8:12] == b"WEBP":
            ext = "webp"
        else:
            raise ValueError("Unsupported image format")
        today = pendulum.now(self.config.app.timezone).format("YYYY-MM-DD")
        directory = self.config.app.output_dir / today
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"mengmaai_{time.time_ns()}.{ext}"
        path.write_bytes(data)
        return path

    def _resolve(self, result) -> Tuple[Optional[str], Optional[Path]]:
        for url, encoded in self._images(result):
            if url:
                try:
                    # CDN 或签名地址不应收到供应商的 Bearer 密钥。
                    response = requests.get(url, timeout=30)
                    response.raise_for_status()
                    return url, self._save(response.content)
                except Exception:
                    logger.warning("Mengmaai image download failed")
            if encoded:
                try:
                    raw = re.sub(r"^data:image/[\w.+-]+;base64,", "", encoded.strip())
                    return url, self._save(base64.b64decode(raw, validate=True))
                except Exception:
                    logger.warning("Mengmaai inline image unavailable")
            if url:
                return url, None
        return None, None

    @staticmethod
    def _log_http_failure(response, status: int, attempt: int) -> bool:
        """只记录固定枚举，返回是否应停止重试。"""
        try:
            data = response.json()
        except Exception:
            data = None
        error = data.get("error", data) if isinstance(data, dict) else None
        fields = error if isinstance(error, dict) else {}
        code = fields.get("code")
        param = fields.get("param")
        if code not in ("invalid_request_error", "invalid_parameter", "invalid_value",
                        "invalid_size", "unsupported_size", "model_not_found", "rate_limit_exceeded"):
            code = "unknown"
        if param not in ("size", "resolution", "model", "n", "prompt"):
            param = "unknown"
        logger.warning("Mengmaai attempt=%d status=%d category=http_error code=%s param=%s",
                       attempt, status, code, param)
        return 400 <= status < 500 and status not in (408, 409, 425, 429)

    def generate(self, request: ContentRequest) -> Optional[GeneratedContent]:
        if not self.is_available():
            return None
        api = self.config.mengmaai
        prepared = self._prepare_prompt(request)
        payload = {
            "model": api.model, "prompt": prepared["prompt"],
            "resolution": "2k", "size": "2048x1536", "n": 1,
        }
        attempts = self.config.app.max_retry_attempts
        for attempt in range(attempts):
            status = None
            try:
                response = requests.post(
                    f"{api.base_url}/images/generations",
                    headers={"Authorization": f"Bearer {api.api_key}"},
                    json=payload, timeout=self.config.app.image_generation_timeout,
                    allow_redirects=False,
                )
                status = response.status_code
                if type(status) is not int or not 100 <= status <= 599:
                    raise ValueError("Invalid HTTP status")
                if not 200 <= status < 300:
                    if self._log_http_failure(response, status, attempt + 1):
                        return None
                else:
                    try:
                        result = response.json()
                    except Exception:
                        logger.warning("Mengmaai attempt=%d status=%d category=parse_error", attempt + 1, status)
                    else:
                        url, path = self._resolve(result)
                        if url or path:
                            logger.info("Mengmaai attempt=%d status=%d category=success", attempt + 1, status)
                            return GeneratedContent(
                                image_url=url, image_path=path, source="ai_generated",
                                metadata={**prepared, "generator": "mengmaai", "attempt": attempt + 1},
                            )
                        category = "provider_error" if isinstance(result, dict) and result.get("error") else "no_image"
                        logger.warning("Mengmaai attempt=%d status=%d category=%s", attempt + 1, status, category)
            except Exception as exc:
                response = getattr(exc, "response", None)
                http = getattr(response, "status_code", None)
                if type(http) is int and 100 <= http <= 599 and not 200 <= http < 300:
                    if self._log_http_failure(response, http, attempt + 1):
                        return None
                else:
                    category = "response_error" if status is not None else "request_error"
                    logger.warning("Mengmaai attempt=%d category=%s", attempt + 1, category)
            if attempt + 1 < attempts:
                time.sleep(self.config.app.retry_delay_base ** attempt)
        return None


class UnsplashImageGenerator(ContentGenerator):
    """Unsplash 图片匹配器"""

    def is_available(self) -> bool:
        return bool(self.config.unsplash.api_key)

    def generate(self, request: ContentRequest) -> Optional[GeneratedContent]:
        if not self.is_available():
            logger.warning("Unsplash generator not available")
            return None

        try:
            # 提取关键词
            keywords = self._extract_keywords(request.sentence)

            # 搜索图片
            for keyword_set in keywords:
                query = " ".join(keyword_set)
                image_url = self._search_unsplash(query)

                if image_url:
                    # 下载图片
                    image_path = self._download_image(image_url, "unsplash")

                    return GeneratedContent(
                        image_url=image_url,
                        image_path=image_path,
                        source="api_matched",
                        metadata={
                            "generator": "unsplash",
                            "query": query,
                            "keywords": keyword_set
                        }
                    )

            logger.warning("No suitable Unsplash images found")
            return None

        except Exception as e:
            logger.error(f"Unsplash image search error: {e}")
            return None

    def _extract_keywords(self, sentence: str) -> List[List[str]]:
        """从诗句中提取关键词"""
        keyword_sets = []

        # 基于字符匹配
        for char in sentence:
            if char in POETRY_KEYWORD_MAPPING:
                keyword_sets.append(POETRY_KEYWORD_MAPPING[char])

        # 如果没有匹配到关键词，使用默认关键词
        if not keyword_sets:
            keyword_sets.append(POETRY_KEYWORD_MAPPING["default"])

        return keyword_sets

    def _search_unsplash(self, query: str) -> Optional[str]:
        """搜索 Unsplash 图片"""
        try:
            headers = {"Authorization": f"Client-ID {self.config.unsplash.api_key}"}
            params = {
                "query": query,
                "per_page": 10,
                "orientation": "landscape"
            }

            response = requests.get(
                self.config.unsplash.search_endpoint,
                headers=headers,
                params=params,
                timeout=self.config.unsplash.timeout
            )

            if response.status_code == 200:
                data = response.json()
                results = data.get("results", [])

                if results:
                    # 随机选择一张图片
                    photo = random.choice(results)
                    return photo["urls"]["regular"]

            logger.warning(f"Unsplash search failed: {response.status_code}")
            return None

        except Exception as e:
            logger.error(f"Unsplash search error: {e}")
            return None

    def _download_image(self, url: str, prefix: str) -> Optional[Path]:
        """下载图片到本地"""
        try:
            import pendulum

            # 创建输出目录
            today = pendulum.now(self.config.app.timezone).format("YYYY-MM-DD")
            output_dir = self.config.app.output_dir / today
            output_dir.mkdir(parents=True, exist_ok=True)

            # 生成文件名
            timestamp = int(time.time())
            filename = f"{prefix}_{timestamp}_0.jpg"
            filepath = output_dir / filename

            # 下载图片
            response = requests.get(url, timeout=30)
            response.raise_for_status()

            with open(filepath, 'wb') as f:
                f.write(response.content)

            logger.info(f"Image downloaded to {filepath}")
            return filepath

        except Exception as e:
            logger.error(f"Failed to download image: {e}")
            return None


class StaticImageGenerator(ContentGenerator):
    """静态图片备选器"""

    def is_available(self) -> bool:
        return len(self.config.app.static_fallback_images) > 0

    def generate(self, request: ContentRequest) -> Optional[GeneratedContent]:
        if not self.is_available():
            logger.warning("Static generator not available")
            return None

        try:
            # 随机选择一张静态图片
            image_url = random.choice(self.config.app.static_fallback_images)

            # 下载图片
            image_path = self._download_image(image_url, "static")

            return GeneratedContent(
                image_url=image_url,
                image_path=image_path,
                source="static_fallback",
                metadata={
                    "generator": "static",
                    "fallback": True
                }
            )

        except Exception as e:
            logger.error(f"Static image generation error: {e}")
            return None

    def _download_image(self, url: str, prefix: str) -> Optional[Path]:
        """下载图片到本地"""
        try:
            import pendulum

            # 创建输出目录
            today = pendulum.now(self.config.app.timezone).format("YYYY-MM-DD")
            output_dir = self.config.app.output_dir / today
            output_dir.mkdir(parents=True, exist_ok=True)

            # 生成文件名
            timestamp = int(time.time())
            filename = f"{prefix}_{timestamp}_0.jpg"
            filepath = output_dir / filename

            # 下载图片
            response = requests.get(url, timeout=30)
            response.raise_for_status()

            with open(filepath, 'wb') as f:
                f.write(response.content)

            logger.info(f"Image downloaded to {filepath}")
            return filepath

        except Exception as e:
            logger.error(f"Failed to download image: {e}")
            return None


class ContentGenerationService:
    """内容生成服务 - 实现优雅降级策略"""

    def __init__(self, config: MoningConfig):
        self.config = config
        self.generators = [
            MengmaaiImageGenerator(config),
            UnsplashImageGenerator(config),
            StaticImageGenerator(config)
        ]

    def generate_content(self, request: ContentRequest) -> Optional[GeneratedContent]:
        """生成内容，按优先级尝试各个生成器"""
        logger.info(f"Starting content generation for: {request.sentence[:50]}...")

        for i, generator in enumerate(self.generators):
            generator_name = generator.__class__.__name__

            if not generator.is_available():
                logger.info(f"{generator_name} is not available, skipping")
                continue

            logger.info(f"Trying {generator_name} (priority {i+1})")

            try:
                content = generator.generate(request)
                if content:
                    logger.info(f"Successfully generated content using {generator_name}")
                    return content
                else:
                    logger.warning(f"{generator_name} failed to generate content")

            except Exception:
                logger.error("%s generation failed", generator_name)

        logger.error("All content generators failed")
        return None

    def get_available_generators(self) -> List[str]:
        """获取可用的生成器列表"""
        return [
            generator.__class__.__name__
            for generator in self.generators
            if generator.is_available()
        ]


def get_sentence_from_api(api_url: str) -> str:
    """从 API 获取诗句"""
    try:
        response = requests.get(api_url, timeout=10)
        if response.status_code == 200:
            data = response.json()
            content = data.get("content", "")
            origin = data.get("origin", "")
            author = data.get("author", "")

            if content:
                # 格式化诗句
                if origin and author:
                    return f"{content}\r\n——{author}《{origin}》"
                else:
                    return content

        logger.warning(f"Failed to get sentence from API: {response.status_code}")
        return ""

    except Exception as e:
        logger.error(f"Failed to get sentence from API: {e}")
        return ""
