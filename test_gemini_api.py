#!/usr/bin/env python3
"""
Gemini Imagen API 连接测试脚本
"""

import os
import sys
from openai import OpenAI

def test_gemini_imagen_api():
    """测试Gemini Imagen API连接"""

    # API配置
    api_key = os.environ.get("GEMINI_IMAGEN_API_KEY", "sk-mEbMj3XNVHDsR5bMM0kqqnyQehfODnCwbEpB1EDxACXnhl8X")
    api_base = os.environ.get("GEMINI_IMAGEN_API_BASE", "https://free.nanohajimi.mom/v1")
    model = os.environ.get("GEMINI_IMAGEN_MODEL", "gemini-imagen")

    print(f"🔧 测试配置:")
    print(f"API Key: {api_key[:20]}...")
    print(f"API Base: {api_base}")
    print(f"Model: {model}")
    print()

    if not api_key:
        print("❌ 错误: GEMINI_IMAGEN_API_KEY 未设置")
        return False

    try:
        # 创建客户端
        client = OpenAI(
            api_key=api_key,
            base_url=api_base
        )

        print("🔍 测试1: Images API")
        try:
            response = client.images.generate(
                model=model,
                prompt="A beautiful landscape with mountains and water",
                size="1024x1024",
                quality="standard",
                n=1
            )

            if response.data and len(response.data) > 0:
                image_url = response.data[0].url
                print(f"✅ Images API 成功: {image_url}")
                return True
            else:
                print("⚠️ Images API 返回空结果")
        except Exception as e:
            print(f"❌ Images API 失败: {e}")

        print("\n🔍 测试2: Chat API (备用)")
        try:
            chat_response = client.chat.completions.create(
                model=model,
                messages=[{
                    "role": "user",
                    "content": "Generate an image: A beautiful landscape with mountains and water"
                }],
                max_tokens=500
            )

            if chat_response.choices and len(chat_response.choices) > 0:
                response_text = chat_response.choices[0].message.content
                print(f"✅ Chat API 成功: {response_text[:100]}...")

                # 检查是否包含图片URL
                import re
                url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+\.(?:jpg|jpeg|png|gif|webp)'
                urls = re.findall(url_pattern, response_text)

                if urls:
                    print(f"🖼️ 找到图片URL: {urls[0]}")
                    return True
                else:
                    print("⚠️ Chat API 响应中未找到图片URL")
            else:
                print("❌ Chat API 返回空结果")

        except Exception as e:
            print(f"❌ Chat API 失败: {e}")

    except Exception as e:
        print(f"❌ 客户端创建失败: {e}")

    return False

if __name__ == "__main__":
    print("🧪 Gemini Imagen API 连接测试")
    print("=" * 50)

    success = test_gemini_imagen_api()

    print("\n" + "=" * 50)
    if success:
        print("🎉 测试成功! Gemini Imagen API 工作正常")
        sys.exit(0)
    else:
        print("💥 测试失败! 请检查API配置")
        sys.exit(1)