# 样例输出（节选）

## Markdown 输出（默认）

### 公众号图文（示例）

```markdown
# AIGC 应用趋势：从工具到生产力变革

> 通过三个趋势观察 AIGC 如何在各行业形成可落地的生产力。

## 趋势一：行业场景化落地
AIGC 正从通用能力走向垂直场景，企业更关注可量化的降本增效。

## 趋势二：人机协作成为常态
基于工作流的协作正在取代单点工具，工作流程可追溯、可复用。

## 参考来源
- https://news.google.com/
- https://duckduckgo.com/
```

### 小红书图文（示例）

```markdown
# AIGC 真的能提效吗？3 个趋势看懂

## 正文
- 趋势1：行业化落地比通用更重要
- 趋势2：人机协作流程化，比工具更关键
- 趋势3：内容生产从“写作”变成“编排”

## 标签
#AIGC #效率提升 #趋势洞察

## 引导语
你最想用 AIGC 解决哪个问题？评论区聊聊～

## 配图提示词
科技感办公桌面，简洁插画风，柔和光影

## 参考来源
- https://news.google.com/
- https://duckduckgo.com/
```

## JSON 输出（--output-format json）

### 公众号图文（示例）

```json
{
  "title": "AIGC 应用趋势：从工具到生产力变革",
  "summary": "通过三个趋势观察 AIGC 如何在各行业形成可落地的生产力。",
  "sections": [
    {
      "heading": "趋势一：行业场景化落地",
      "content": "AIGC 正从通用能力走向垂直场景，企业更关注可量化的降本增效。"
    },
    {
      "heading": "趋势二：人机协作成为常态",
      "content": "基于工作流的协作正在取代单点工具，工作流程可追溯、可复用。"
    }
  ],
  "references": [
    "https://news.google.com/",
    "https://duckduckgo.com/"
  ]
}
```

### 小红书图文（示例）

```json
{
  "cover_title": "AIGC 真的能提效吗？3 个趋势看懂",
  "body": [
    "趋势1：行业化落地比通用更重要",
    "趋势2：人机协作流程化，比工具更关键",
    "趋势3：内容生产从“写作”变成“编排”"
  ],
  "tags": ["#AIGC", "#效率提升", "#趋势洞察"],
  "cta": "你最想用 AIGC 解决哪个问题？评论区聊聊～",
  "image_prompt": "科技感办公桌面，简洁插画风，柔和光影",
  "references": [
    "https://news.google.com/",
    "https://duckduckgo.com/"
  ]
}
```
