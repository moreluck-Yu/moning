# Gemini Imagen API 配置建议

## 🔧 GitHub Secrets 配置

### 选项1：OpenAI官方端点
GEMINI_IMAGEN_API_BASE=https://api.openai.com/v1
GEMINI_IMAGEN_MODEL=dall-e-3

### 选项2：DeepSeek端点
GEMINI_IMAGEN_API_BASE=https://api.deepseek.com/v1
GEMINI_IMAGEN_MODEL=dall-e-3

### 选项3：其他兼容端点
GEMINI_IMAGEN_API_BASE=https://api.together.xyz/v1
GEMINI_IMAGEN_MODEL=dall-e-3

## 🚀 测试步骤

1. 更新GitHub Secrets中的API配置
2. 重新运行GitHub Actions
3. 检查日志中的连接状态

## 📋 备用方案

如果所有API都失败，系统会自动降级到：
1. Unsplash API（已验证工作正常）
2. 静态备选图片

这确保了系统的可靠性。