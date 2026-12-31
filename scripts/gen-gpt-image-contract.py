#!/usr/bin/env python3
"""Generate the bilingual GPT Image contract and API documentation."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STANDARD_MODEL = "gpt-image-2.6"
FLARE_MODEL = "gpt-image-2.6-flare"
SUNBURST_MODEL = "gpt-image-2.6-sunburst"
SERIES_MODELS = [STANDARD_MODEL, FLARE_MODEL, SUNBURST_MODEL]
OTHER_MODELS = ["gpt-image-2.5-sunburst"]
PATH = "/v1/images/generations"

RATIOS = [
    ("1:1", "1024x1024", "2048x2048", "2880x2880"),
    ("3:2", "1536x1024", "2048x1360", "3520x2336"),
    ("2:3", "1024x1536", "1360x2048", "2336x3520"),
    ("4:3", "1024x768", "2048x1536", "3312x2480"),
    ("3:4", "768x1024", "1536x2048", "2480x3312"),
    ("5:4", "1280x1024", "2560x2048", "3216x2576"),
    ("4:5", "1024x1280", "2048x2560", "2576x3216"),
    ("16:9", "1536x864", "2048x1152", "3840x2160"),
    ("9:16", "864x1536", "1152x2048", "2160x3840"),
    ("21:9", "2016x864", "2688x1152", "3840x1648"),
]


def localized(zh, chinese, english):
    return chinese if zh else english


def series_schema(zh, model_id, title, version_field):
    reference_description = localized(
        zh,
        "参考图输入：JPEG、PNG 或 WebP，单张最多 20 MiB（20971520 字节）；支持公网 HTTP(S) URL 或纯 Base64 Data URL（data:image/png;base64,...、data:image/jpeg;base64,...、data:image/webp;base64,...）。所有参考图字段合计 0 到 16 张；优先使用 image_urls，兼容 image、images、input_image、input_images、input_reference。暂不接受 GIF / BMP 参考图、文件上传或 multipart 表单。",
        "Reference image input in JPEG, PNG, or WebP format, up to 20 MiB (20971520 bytes) per image. Accepts public HTTP(S) URLs or image Base64 Data URLs (data:image/png;base64,..., data:image/jpeg;base64,..., data:image/webp;base64,...). Supports 0 to 16 images in total across aliases; prefer image_urls (also accepts image, images, input_image, input_images, and input_reference). GIF/BMP references, file uploads, and multipart form submissions are not supported.",
    )
    reference_item = {
        "type": "string",
        "description": reference_description,
    }
    reference_field = {
        "oneOf": [
            reference_item,
            {"type": "array", "maxItems": 16, "items": reference_item},
        ],
        "description": reference_description,
    }
    size_values = ["auto"] + [ratio for ratio, *_ in RATIOS]
    size_description = localized(
        zh,
        "输出画幅比例：支持 auto 或 10 种比例（1:1、3:2、2:3、4:3、3:4、5:4、4:5、16:9、9:16、21:9），默认 auto（文生图使用 1:1，参考图编辑匹配首图最近比例）。size 与 aspect_ratio 同时传入时必须一致；不接受像素宽高字符串（如 1024x1024）或 1:2 / 2:1 / 9:21 / 3:1 / 1:3。",
        "Output aspect ratio: auto or one of 10 supported ratios (1:1, 3:2, 2:3, 4:3, 3:4, 5:4, 4:5, 16:9, 9:16, 21:9), defaulting to auto (1:1 for text-to-image, closest supported ratio to the first reference image for editing). If both size and aspect_ratio are supplied, they must match. Pixel dimensions (such as 1024x1024) and ratios 1:2, 2:1, 9:21, 3:1, 1:3 are rejected.",
    )
    properties = {
        "model": {"type": "string", "enum": [model_id], "default": model_id},
        "prompt": {
            "type": "string",
            "minLength": 1,
            "maxLength": 32000,
            "description": localized(
                zh,
                "必填，非空图像生成或编辑提示词，不超过 32000 个 Unicode 字符（全空白无效）。",
                "Required non-empty image generation or editing prompt, up to 32000 Unicode characters (whitespace-only prompts are rejected).",
            ),
        },
        "resolution": {
            "type": "string",
            "enum": ["1K", "2K", "4K"],
            "default": "1K",
            "description": localized(
                zh,
                "输出分辨率档位：1K（默认，$0.011/张）、2K（$0.039/张）或 4K（$0.052/张）；大小写均可。经济分组 gpt-image-2.6-eco 按 0.65x 计费（1K $0.00715 / 2K $0.02535 / 4K $0.0338）。",
                "Output resolution tier: 1K (default, $0.011 per image), 2K ($0.039 per image), or 4K ($0.052 per image). Case-insensitive. Economy group gpt-image-2.6-eco bills at 0.65x ($0.00715 / $0.02535 / $0.0338).",
            ),
        },
        "size": {"type": "string", "enum": size_values, "default": "auto", "description": size_description},
        "aspect_ratio": {"type": "string", "enum": size_values, "description": size_description},
        "quality": {
            "type": "string",
            "enum": ["auto", "low", "medium", "high", "xhigh", "max"],
            "description": localized(
                zh,
                "画质档位：auto、low、medium、high、xhigh、max；省略时由模型自动选择。不改变按张单价。",
                "Quality level: auto, low, medium, high, xhigh, or max. Chosen automatically when omitted. Does not change per-image price.",
            ),
        },
        "complexity": {
            "type": "string",
            "enum": ["low", "medium", "high"],
            "description": localized(
                zh,
                "画面规划复杂度：low、medium、high。不改变按张单价。",
                "Scene planning complexity: low, medium, or high. Does not change per-image price.",
            ),
        },
        "output_format": {
            "type": "string",
            "enum": ["png", "jpeg", "webp"],
            "default": "png",
            "description": localized(
                zh,
                "静图输出格式：png（默认）、jpeg（兼容 jpg 别名）或 webp；不改变单价。暂不支持 gif 与 svg。",
                "Static output image format: png (default), jpeg (jpg alias accepted), or webp. Does not change price. GIF and SVG are not supported.",
            ),
        },
        "n": {
            "type": "integer",
            "enum": [1],
            "default": 1,
            "description": localized(
                zh,
                "单次生成张数：仅支持 1（省略默认 1，n 大于 1 返回 HTTP 400）。",
                "Number of images per request: only 1 is supported (defaults to 1 when omitted; n > 1 returns HTTP 400).",
            ),
        },
    }
    if version_field is not None:
        properties["version"] = version_field
    properties.update(
        {
            key: reference_field
            for key in ("image_urls", "image", "images", "input_image", "input_images", "input_reference")
        }
    )
    return {
        "title": title,
        "type": "object",
        "required": ["model", "prompt"],
        "additionalProperties": False,
        "properties": properties,
    }


def standard_schema(zh):
    return series_schema(
        zh,
        STANDARD_MODEL,
        localized(zh, "GPT Image 2.6（统一兼容入口）", "GPT Image 2.6 (Unified Compatible Entry)"),
        {
            "type": "string",
            "enum": ["flare", "sunburst"],
            "default": "flare",
            "description": localized(
                zh,
                "模型变体：flare（默认，侧重生成速度）或 sunburst（侧重精细构图与多轮编辑一致性）。两者定价与参数约束一致。",
                "Model variant: flare (default, built for fast iteration) or sunburst (built for editing precision and multi-round consistency). Both share identical pricing and parameter limits.",
            ),
        },
    )


def flare_schema(zh):
    return series_schema(
        zh,
        FLARE_MODEL,
        localized(zh, "GPT Image 2.6 Flare（独立锁定 Flare）", "GPT Image 2.6 Flare (Dedicated Flare)"),
        {
            "type": "string",
            "enum": ["flare"],
            "description": localized(
                zh,
                "可选，仅接受 flare；传入 sunburst 或其他值会在预扣费前返回 HTTP 400。",
                "Optional; only flare is accepted. Passing sunburst or any other value returns HTTP 400 before billing.",
            ),
        },
    )


def sunburst_schema(zh):
    return series_schema(
        zh,
        SUNBURST_MODEL,
        localized(zh, "GPT Image 2.6 Sunburst（独立锁定 Sunburst）", "GPT Image 2.6 Sunburst (Dedicated Sunburst)"),
        {
            "type": "string",
            "enum": ["sunburst"],
            "description": localized(
                zh,
                "可选，仅接受 sunburst；传入 flare 或其他值会在预扣费前返回 HTTP 400。",
                "Optional; only sunburst is accepted. Passing flare or any other value returns HTTP 400 before billing.",
            ),
        },
    )


def other_schema(zh):
    return {
        "title": localized(zh, "既有独立型号（gpt-image-2.5-sunburst）", "Retained Separate Model (gpt-image-2.5-sunburst)"),
        "type": "object",
        "required": ["model", "prompt"],
        "properties": {
            "model": {"type": "string", "enum": OTHER_MODELS},
            "prompt": {
                "type": "string",
                "description": localized(
                    zh,
                    "独立型号保留既有独立合同；公开目录中 gpt-image-2.5 与 gpt-image-2.5-flare 已下架，新接入请直接使用 gpt-image-2.6、gpt-image-2.6-flare 或 gpt-image-2.6-sunburst。",
                    "Retained separate model with its own standalone contract. gpt-image-2.5 and gpt-image-2.5-flare have been delisted from the public catalog; new integrations should use gpt-image-2.6, gpt-image-2.6-flare, or gpt-image-2.6-sunburst.",
                ),
            },
            "n": {"type": "integer"},
            "size": {"type": "string"},
            "quality": {"type": "string"},
        },
    }


for lang in ("en", "zh"):
    zh = lang == "zh"
    title = localized(zh, "GPT Image 图像生成", "GPT Image Generation")
    description = localized(
        zh,
        "GPT Image 2.6 系列（gpt-image-2.6、gpt-image-2.6-flare、gpt-image-2.6-sunburst）异步图像生成与多参考图编辑接口规范及定价说明。",
        "API contract and pricing for the GPT Image 2.6 series (gpt-image-2.6, gpt-image-2.6-flare, gpt-image-2.6-sunburst) asynchronous image generation and multi-reference editing.",
    )
    example = {
        "model": FLARE_MODEL,
        "prompt": localized(
            zh,
            "一只橘猫趴在阳光窗台上，雨后城市背景，温暖电影光影",
            "An orange cat resting on a sunny windowsill overlooking a city after rain, warm cinematic lighting",
        ),
        "resolution": "1K",
        "size": "16:9",
        "quality": "high",
        "output_format": "png",
        "n": 1,
    }
    sunburst_example = {
        "model": SUNBURST_MODEL,
        "prompt": localized(
            zh,
            "保留主体构图与材质细节，将背景替换为黄昏海边露台",
            "Preserve the subject composition and textures while replacing the background with a coastal terrace at dusk",
        ),
        "resolution": "2K",
        "size": "16:9",
        "image_urls": ["https://example.com/reference.png"],
        "n": 1,
    }
    response = {
        "type": "object",
        "description": localized(
            zh,
            "异步提交回执：记录返回的 task_id（或 id），随后轮询 GET /v1/images/tasks/{task_id} 获取状态与结果，并通过 result_url、GET /v1/images/{task_id}/content 或 GET /v1/tasks/{task_id}/artifacts 下载成品图片。",
            "Asynchronous submission receipt. Record the returned task_id (or id), poll GET /v1/images/tasks/{task_id} for completion status and image output, and download via result_url, GET /v1/images/{task_id}/content, or GET /v1/tasks/{task_id}/artifacts.",
        ),
        "properties": {
            "id": {"type": "string"},
            "task_id": {"type": "string"},
            "status": {"type": "string"},
            "model": {"type": "string"},
            "created_at": {"type": "integer"},
        },
    }
    op = {
        "summary": title,
        "operationId": "generateGPTImage",
        "description": description,
        "security": [{"BearerAuth": []}],
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {
                        "oneOf": [
                            standard_schema(zh),
                            flare_schema(zh),
                            sunburst_schema(zh),
                            other_schema(zh),
                        ]
                    },
                    "example": example,
                }
            },
        },
        "responses": {
            "200": {
                "description": localized(zh, "已受理的异步生图任务。", "Accepted asynchronous image generation task."),
                "content": {"application/json": {"schema": response}},
            }
        },
    }
    errors = {
        "400": ("输入参数无效、变体与固定模型 ID 冲突，或超出已审核契约范围。", "Invalid input, version conflicts with the dedicated model ID, or parameters outside the reviewed contract."),
        "401": ("需要身份验证。", "Authentication required."),
        "402": ("额度不足。", "Insufficient quota."),
        "403": ("无权访问。", "Forbidden."),
        "429": ("请求过于频繁。", "Rate limit exceeded."),
        "500": ("服务错误。", "Server error."),
    }
    for status, texts in errors.items():
        op["responses"][status] = {"description": localized(zh, *texts)}
    spec = {
        "openapi": "3.0.3",
        "info": {"title": title, "version": "2.6.1"},
        "servers": [{"url": "https://api.omnimux.ai"}],
        "paths": {PATH: {"post": op}},
        "components": {"securitySchemes": {"BearerAuth": {"type": "http", "scheme": "bearer"}}},
    }
    dest = ROOT / "openapi/ops/image" / lang / "gpt-image.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n")

    notice = localized(
        zh,
        "公开目录已完成升级：除统一兼容入口 `gpt-image-2.6`（支持 `version=flare|sunburst`，默认 `flare`）外，现新增独立锁定型号 `gpt-image-2.6-flare` 与 `gpt-image-2.6-sunburst`，三者定价与参数规格完全一致。`gpt-image-2.5` 与 `gpt-image-2.5-flare` 已从公开目录退市，既有独立型号 `gpt-image-2.5-sunburst` 保留其原有合同与线路。",
        "Public catalog updated: alongside the unified compatible entry `gpt-image-2.6` (supporting `version=flare|sunburst`, defaulting to `flare`), two dedicated variant models are now available: `gpt-image-2.6-flare` and `gpt-image-2.6-sunburst`. All three share identical pricing and parameter limits. `gpt-image-2.5` and `gpt-image-2.5-flare` have been delisted from the public catalog, while `gpt-image-2.5-sunburst` retains its separate route and contract.",
    )
    heading = localized(
        zh,
        "## 标准规格（`gpt-image-2.6` / `gpt-image-2.6-flare` / `gpt-image-2.6-sunburst`）",
        "## Standard Specifications (`gpt-image-2.6` / `gpt-image-2.6-flare` / `gpt-image-2.6-sunburst`)",
    )
    models_table = localized(
        zh,
        "| 模型 ID | 变体行为 | 说明 |\n| --- | --- | --- |\n| `gpt-image-2.6` | 接受 `version=flare`（默认）或 `sunburst` | 统一兼容入口，适合希望通过参数切换变体的集成方 |\n| `gpt-image-2.6-flare` | 固定锁定 `flare` | 独立型号；省略 `version` 或传 `flare` 均可用，传 `sunburst` 返回 HTTP 400 |\n| `gpt-image-2.6-sunburst` | 固定锁定 `sunburst` | 独立型号；省略 `version` 或传 `sunburst` 均可用，传 `flare` 返回 HTTP 400 |",
        "| Model ID | Variant Behavior | Notes |\n| --- | --- | --- |\n| `gpt-image-2.6` | Accepts `version=flare` (default) or `sunburst` | Unified compatible entry for callers switching variants by parameter |\n| `gpt-image-2.6-flare` | Locked to `flare` | Dedicated model; omit `version` or pass `flare` (passing `sunburst` returns HTTP 400) |\n| `gpt-image-2.6-sunburst` | Locked to `sunburst` | Dedicated model; omit `version` or pass `sunburst` (passing `flare` returns HTTP 400) |",
    )
    introduction = localized(
        zh,
        "三款公开模型共享同一套异步合同，仅接受 JSON 提交（不支持 multipart 文件上传），通过 `POST /v1/images/generations` 创建异步任务并返回 `task_id`，随后轮询 `GET /v1/images/tasks/{task_id}` 获取生成状态与图片结果，并可通过 `GET /v1/images/{task_id}/content`（或 `GET /v1/tasks/{task_id}/artifacts`）下载成品。每次固定生成 1 张静态图片（`n` 省略或为 `1`），支持 `png`（默认）、`jpeg`（含 `jpg` 别名）或 `webp`。",
        "All three public models share the same asynchronous contract. Send JSON payloads only (multipart uploads are not accepted) to `POST /v1/images/generations` to submit an asynchronous task and receive a `task_id`, then poll `GET /v1/images/tasks/{task_id}` for completion status and image output, and download via `GET /v1/images/{task_id}/content` (or `GET /v1/tasks/{task_id}/artifacts`). Each request produces 1 static image (`n` omitted or `1`) in `png` (default), `jpeg` (`jpg` alias accepted), or `webp` format.",
    )
    res_header = localized(
        zh,
        "| 比例 (`size` / `aspect_ratio`) | 1K 输出像素 | 2K 输出像素 | 4K 输出像素 |\n| --- | --- | --- | --- |",
        "| Ratio (`size` / `aspect_ratio`) | 1K Pixels | 2K Pixels | 4K Pixels |\n| --- | --- | --- | --- |",
    )
    table = res_header + "\n" + "\n".join(f"| {r} | {p1} | {p2} | {p4} |" for r, p1, p2, p4 in RATIOS)
    dimensions = localized(
        zh,
        "`resolution` 支持 `1K`（默认）、`2K`、`4K`（大小写不敏感）；`size` / `aspect_ratio` 支持 `auto`（默认，文生图按 `1:1`，编辑按首张参考图匹配最近比例）及上表 10 种比例。若同时传递 `size` 与 `aspect_ratio` 必须一致。不接受像素宽高值（如 `1024x1024`、`width`/`height`）及 `1:2`、`2:1`、`9:21`、`3:1`、`1:3`。",
        "Set `resolution` to `1K` (default), `2K`, or `4K` (case-insensitive), and `size` / `aspect_ratio` to `auto` (default: `1:1` for text-to-image or closest ratio to the first reference image for editing) or one of the 10 listed ratios. When both `size` and `aspect_ratio` are passed, they must match. Pixel dimensions (such as `1024x1024`, `width`, `height`) and ratios `1:2`, `2:1`, `9:21`, `3:1`, `1:3` are rejected with HTTP 400.",
    )
    variants = localized(
        zh,
        "## 变体、画质与复杂度\n\n- `version`：在 `gpt-image-2.6` 上可选 `flare`（默认，优先生成速度）或 `sunburst`（优先构图细节与多轮编辑一致性）；在 `gpt-image-2.6-flare` 与 `gpt-image-2.6-sunburst` 上可省略，若显式传入必须与模型 ID 一致，冲突时会在预扣费前返回 HTTP 400。\n- `quality`：`auto`、`low`、`medium`、`high`、`xhigh`、`max`（可选，省略由模型自动决定）。\n- `complexity`：`low`、`medium`、`high`（可选，控制场景规划精细度）。\n- 提示词 `prompt`：必填且非全空白，不超过 **32000 个 Unicode 字符**。",
        "## Variants, Quality, and Complexity\n\n- `version`: on `gpt-image-2.6`, choose `flare` (default, optimized for speed) or `sunburst` (optimized for composition detail and editing consistency). On `gpt-image-2.6-flare` and `gpt-image-2.6-sunburst`, `version` is optional and, if provided, must match the model ID (mismatches return HTTP 400 before billing).\n- `quality`: `auto`, `low`, `medium`, `high`, `xhigh`, or `max` (optional; chosen automatically when omitted).\n- `complexity`: `low`, `medium`, or `high` (optional; controls scene planning detail).\n- `prompt`: required, non-whitespace, up to **32000 Unicode characters**.",
    )
    references = localized(
        zh,
        "## 多参考图输入（0 至 16 张）\n\n文生图可不传参考图；图像编辑支持通过 `image_urls`（推荐，兼容别名 `image`、`images`、`input_image`、`input_images`、`input_reference`）传入 **0 到 16 张**参考图。\n\n- 格式限制：仅接受 PNG、JPEG、WebP（不接受 GIF / BMP）。\n- 单张上限：**20 MiB（20971520 字节）**。\n- 传递形式：公网可访问的 HTTP(S) URL，或合规的图片 Base64 Data URL（如 `data:image/png;base64,...`）。\n- 对图生图专用编辑路径 `/v1/images/edits`，必须至少提供 1 张有效参考图。",
        "## Reference Images (0 to 16)\n\nReferences are optional for text-to-image generation and supported up to **16 images total** via `image_urls` (preferred; aliases `image`, `images`, `input_image`, `input_images`, `input_reference`).\n\n- Accepted formats: PNG, JPEG, and WebP only (GIF and BMP are rejected).\n- Max size per image: **20 MiB (20971520 bytes)**.\n- Accepted values: publicly accessible HTTP(S) URLs or valid image Base64 Data URLs (such as `data:image/png;base64,...`).\n- Calling `/v1/images/edits` requires at least 1 reference image.",
    )
    restrictions = localized(
        zh,
        "## 明确拒绝的参数与能力\n\n为保证定价与契约一致，以下请求会在预扣费前直接返回 HTTP 400：\n\n- 批量生成 `n > 1`\n- 透明背景 `background=transparent`\n- 遮罩编辑（`mask` / `mask_url`）、标记叠加编辑（`markup` / `markup_url`）\n- `output_format` 为 `gif` 或 `svg`\n- 独立型号传入冲突的 `version`（例如在 `gpt-image-2.6-flare` 传入 `version=sunburst`）\n- 像素宽高尺寸或 multipart 文件上传",
        "## Unsupported and Rejected Inputs\n\nTo enforce strict contract and billing consistency, the following inputs return HTTP 400 before billing reservation:\n\n- Batch generation `n > 1`\n- Transparent background `background=transparent`\n- Mask editing (`mask`, `mask_url`) or markup editing (`markup`, `markup_url`)\n- `gif` or `svg` output formats\n- Conflicting `version` on dedicated models (for example, `version=sunburst` on `gpt-image-2.6-flare`)\n- Explicit pixel dimensions (`width`, `height`, `1024x1024`) or multipart file uploads",
    )
    pricing = localized(
        zh,
        "## 定价规则\n\n三款模型（`gpt-image-2.6`、`gpt-image-2.6-flare`、`gpt-image-2.6-sunburst`）按实际输出分辨率分三档固定按张计费，**`flare` 与 `sunburst` 完全同价**；画质（`quality`）、复杂度（`complexity`）、输出格式（`png`/`jpeg`/`webp`）以及最多 16 张参考图均**不额外收费**：\n\n| 分辨率 (`resolution`) | 标准分组 `default`（1.0x） | 经济分组 `gpt-image-2.6-eco`（0.65x） |\n| --- | --- | --- |\n| `1K`（默认） | **$0.011** | **$0.00715** |\n| `2K` | **$0.039** | **$0.02535** |\n| `4K` | **$0.052** | **$0.0338** |\n\n失败任务自动全额退还预扣额度。",
        "## Billing\n\nAll three models (`gpt-image-2.6`, `gpt-image-2.6-flare`, `gpt-image-2.6-sunburst`) use fixed per-image pricing tiered strictly by `resolution`, with **`flare` and `sunburst` billed at identical rates**. `quality`, `complexity`, `output_format` (`png`/`jpeg`/`webp`), and up to 16 reference images incur **no surcharge**:\n\n| Resolution (`resolution`) | Standard `default` (1.0x) | Economy `gpt-image-2.6-eco` (0.65x) |\n| --- | --- | --- |\n| `1K` (default) | **$0.011** | **$0.00715** |\n| `2K` | **$0.039** | **$0.02535** |\n| `4K` | **$0.052** | **$0.0338** |\n\nFailed tasks are refunded in full automatically.",
    )
    completion = localized(
        zh,
        "## 任务查询与结果读取\n\n创建请求返回 `200` 与 `task_id` 表示任务已受理，请每隔 3 至 5 秒查询 `GET /v1/images/tasks/{task_id}`，直到 `data.status` 变为 `SUCCESS`（或终态）并从返回数据获取结果；也可直接使用同一 Bearer Token 请求 `GET /v1/images/{task_id}/content`（或通过 `GET /v1/tasks/{task_id}/artifacts` 查询产物地址）下载成品图片。请求超时或断连时应继续轮询原 `task_id`，勿盲目重发造成重复扣费。",
        "## Task Polling and Delivery\n\nHTTP `200` with a `task_id` indicates task acceptance, not immediate image completion. Poll `GET /v1/images/tasks/{task_id}` every 3 to 5 seconds until `data.status` reaches `SUCCESS`, then fetch the resulting image URL or download with your Bearer token via `GET /v1/images/{task_id}/content` (or `GET /v1/tasks/{task_id}/artifacts`). On client timeout or disconnect, continue polling the original `task_id` rather than resubmitting.",
    )
    body = "\n\n".join(
        (
            f"<Note>\n{notice}\n</Note>",
            heading,
            models_table,
            introduction,
            table,
            dimensions,
            variants,
            references,
            restrictions,
            pricing,
            completion,
        )
    )
    task_example = json.dumps(
        {
            "id": "task_01EXAMPLE",
            "task_id": "task_01EXAMPLE",
            "status": "queued",
            "model": FLARE_MODEL,
            "created_at": 1796131420,
        },
        ensure_ascii=False,
    )
    poll_example = json.dumps(
        {
            "code": "success",
            "message": "",
            "data": {
                "task_id": "task_01EXAMPLE",
                "status": "SUCCESS",
                "progress": "100%",
                "result_url": "https://omnimux.ai/v1/images/task_01EXAMPLE/content",
            },
        },
        ensure_ascii=False,
    )
    page = ROOT / lang / "api-reference/image-series/gpt-image/generate.mdx"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(
        f'''---
title: "{title}"
sidebarTitle: "{title}"
description: "{description}"
openapi: "openapi/ops/image/{lang}/gpt-image.json POST {PATH}"
---

{body}

<Panel>
<RequestExample>

```bash flare
curl --request POST \\
  --url https://api.omnimux.ai/v1/images/generations \\
  --header 'Authorization: Bearer <token>' \\
  --header 'Content-Type: application/json' \\
  --data '{json.dumps(example, ensure_ascii=False)}'
```

```bash sunburst
curl --request POST \\
  --url https://api.omnimux.ai/v1/images/generations \\
  --header 'Authorization: Bearer <token>' \\
  --header 'Content-Type: application/json' \\
  --data '{json.dumps(sunburst_example, ensure_ascii=False)}'
```

```bash poll
curl --request GET \\
  --url https://api.omnimux.ai/v1/images/tasks/task_01EXAMPLE \\
  --header 'Authorization: Bearer <token>'
```

</RequestExample>
<ResponseExample>

```json 200 — task accepted
{task_example}
```

```json 200 — task completed
{poll_example}
```

```json 400
{{"error":{{"message":"gpt-image-2.6-flare only supports version=flare","type":"invalid_request_error","code":"invalid_request"}}}}
```

```json 402
{{"error":{{"message":"Insufficient quota","type":"insufficient_quota"}}}}
```

</ResponseExample>
</Panel>
'''
    )
