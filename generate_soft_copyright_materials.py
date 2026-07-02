from __future__ import annotations

from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.text import WD_BREAK
from docx.shared import Pt


ROOT = Path.cwd()
OUT = ROOT / "soft_copyright_materials"

SOFTWARE_NAME = "个人财务账单智能分析系统"
VERSION = "V1.0"
TODAY = date.today().strftime("%Y年%m月%d日")

SOURCE_FILES = [
    "frontend/src/app/page.tsx",
    "frontend/src/lib/api.ts",
    "frontend/src/components/AuthModal.tsx",
    "frontend/src/components/UploadCard.tsx",
    "frontend/src/components/AiInsightPanel.tsx",
    "frontend/src/components/CategoryRulesModal.tsx",
    "frontend/src/components/RecordTable.tsx",
    "frontend/src/components/MonthlyTrendChart.tsx",
    "frontend/src/components/CategoryPieChart.tsx",
    "frontend/src/lib/categoryRules.ts",
    "frontend/src/types/bill.ts",
    "backend/main.py",
    "backend/app/routers/auth.py",
    "backend/app/routers/bills.py",
    "backend/app/routers/analysis.py",
    "backend/app/services/storage.py",
    "backend/app/services/csv_parser.py",
    "backend/app/services/wechat_parser.py",
    "backend/app/services/summary.py",
    "backend/app/models/db_models.py",
    "backend/app/models/bill.py",
    "backend/app/db.py",
    "backend/app/dependencies.py",
]

MANUAL_SECTIONS = [
    (
        "一、软件概述",
        [
            f"{SOFTWARE_NAME}{VERSION} 是一套面向个人用户、家庭用户、自由职业者、小微经营者等群体的 Web 应用软件。系统用于导入支付宝、微信等平台导出的账单文件，对交易记录进行自动解析、清洗、去重、分类、汇总和可视化展示，并结合用户输入的预算信息与历史数据生成消费分析建议。",
            "软件采用前后端分离架构，前端提供浏览器端交互界面，后端提供账单解析、数据存储、用户认证、统计分析和 AI 洞察接口。系统可部署于云端环境，用户通过浏览器访问，也可作为 PWA 添加到移动设备主屏幕使用。",
        ],
    ),
    (
        "二、适用对象",
        [
            "本软件适用于需要整理个人或小规模经营收支流水、查看月度消费结构、分析预算执行情况、追踪历史账单趋势的用户。",
            "系统不限定用户身份，用户可根据自身场景配置预算、分类规则和 AI 分析背景，以获得更贴合实际情况的消费洞察。",
        ],
    ),
    (
        "三、运行环境",
        [
            "客户端环境：支持现代浏览器，包括 Chrome、Edge、Safari、Firefox 等。移动端可通过浏览器访问云端地址，支持添加到主屏幕后以 PWA 形式运行。",
            "前端运行环境：Next.js、React、TypeScript、Tailwind CSS、Recharts。",
            "后端运行环境：Python、FastAPI、Uvicorn、SQLAlchemy、Alembic、Pandas。",
            "数据库环境：SQLite，支持 WAL 模式；可根据部署需求扩展为其他关系型数据库。",
            "部署环境：支持 Docker Compose 本地部署，也支持 Sealos Kubernetes 云端部署。",
        ],
    ),
    (
        "四、软件主要功能",
        [
            "用户注册与登录：用户可通过用户名和密码创建账户，系统使用令牌机制保护后续接口访问。",
            "账单上传与解析：支持上传支付宝 CSV 文件和微信 XLSX/XLS 文件，系统自动识别文件类型并解析交易记录。",
            "数据清洗与去重：系统按订单号等关键字段进行去重，避免重复导入造成统计偏差。",
            "月度账单管理：系统自动识别账单月份，支持查看已有月份、切换月份、删除指定月份记录。",
            "收支汇总：展示总收入、总支出、净额、分类汇总等指标。",
            "明细查询与筛选：支持按收入/支出、分类、关键词等条件筛选交易明细。",
            "图表展示：提供分类占比图和每日趋势图，帮助用户直观看到消费结构和时间分布。",
            "自定义分类规则：用户可在前端配置本地分类规则，对交易记录进行个性化归类。",
            "AI 消费洞察：系统基于当月账单、预算、上月对比数据生成消费结构分析和可执行建议，支持流式输出。",
            "导出与打印：支持导出 CSV，支持通过浏览器打印功能生成 PDF。",
            "主题切换与 PWA：支持亮色/暗色主题切换，支持移动端添加到主屏幕。",
        ],
    ),
    (
        "五、系统登录流程",
        [
            "用户打开系统首页后，如未登录，页面显示登录/注册窗口。",
            "新用户选择注册，输入 2 至 32 个字符的用户名和不少于 6 位的密码，提交后系统创建账户并返回登录令牌。",
            "已有用户选择登录，输入用户名和密码，系统验证通过后进入主仪表盘。",
            "登录令牌保存在客户端，用于访问账单导入、查询、分析等接口。用户退出登录后，本地令牌被清除。",
        ],
    ),
    (
        "六、账单导入流程",
        [
            "用户从支付宝或微信导出原始账单文件。支付宝账单通常为 CSV 格式，微信账单通常为 XLSX 或 XLS 格式。",
            "用户在系统首页的上传区域选择或拖入账单文件。",
            "系统检查文件大小，当前上传限制为 5MB。",
            "系统根据文件扩展名选择对应解析器，将原始账单转换为统一交易记录结构。",
            "用户确认导入后，系统将记录写入数据库，并返回新增条数、跳过重复条数和涉及月份。",
        ],
    ),
    (
        "七、账单查看与分析流程",
        [
            "账单导入完成后，系统自动刷新月份列表，用户可选择某个月份查看数据。",
            "页面上方展示该月收入、支出、净额等汇总卡片。",
            "页面中部通过图表展示分类占比和每日支出趋势。",
            "页面下方展示交易明细表，用户可通过分类、收支类型、关键词等条件筛选。",
            "用户可开启上月对比，系统加载上一月份数据用于趋势参考。",
            "用户可输入预算金额并触发 AI 分析，系统基于账单摘要、分类支出、大额交易和对比数据生成分析建议。",
        ],
    ),
    (
        "八、自定义分类规则",
        [
            "系统提供分类规则管理功能，用户可为常见交易对象、商品名称或关键词配置分类规则。",
            "分类规则保存在浏览器本地存储中，不影响其他用户账户。",
            "当用户查看交易明细时，前端可根据规则对记录进行展示层面的分类修正。",
        ],
    ),
    (
        "九、云端部署说明",
        [
            "本软件支持通过 Docker 镜像部署至 Sealos 云端环境。",
            "后端服务负责 API、数据库访问、用户认证、账单解析和 AI 分析；前端服务负责页面渲染和用户交互。",
            "部署时需配置后端密钥、AI 接口密钥、前端公网地址、后端公网地址等环境变量。",
            "部署完成后，用户通过 Sealos 分配或绑定的前端域名访问系统。",
        ],
    ),
    (
        "十、安全与隐私说明",
        [
            "系统不应在源代码或说明文档中写入真实 API Key、数据库文件、用户真实账单数据或云端 Secret。",
            "用户密码在后端以哈希形式存储，接口通过访问令牌识别当前用户。",
            "账单数据按用户账户隔离查询，用户仅能访问本人导入的数据。",
            "AI 分析功能会根据部署者配置的第三方模型接口处理摘要数据，实际部署时应选择符合自身隐私要求的模型服务。",
        ],
    ),
    (
        "十一、异常处理",
        [
            "当用户上传非支持格式文件时，系统提示仅支持支付宝 CSV 或微信 XLSX/XLS。",
            "当文件超过大小限制时，系统返回文件过大的提示。",
            "当账单格式无法识别时，系统提示用户确认是否为平台导出的原始账单。",
            "当用户未登录或登录令牌失效时，系统清除登录状态并提示重新登录。",
            "当 AI 接口未配置或调用失败时，系统提示相关错误，不影响基本账单查看和统计功能。",
        ],
    ),
    (
        "十二、维护说明",
        [
            "后端数据库结构通过 Alembic 迁移脚本维护。",
            "本地部署可使用 docker compose 启动前后端服务。",
            "云端部署可使用 sealos 目录下的 Kubernetes YAML 清单。",
            "日志默认输出到标准输出，便于云平台统一采集；本地开发可通过环境变量启用文件日志。",
        ],
    ),
]

APPLICATION_INFO_SECTIONS = [
    (
        "一、软件基本信息",
        [
            ("软件全称", SOFTWARE_NAME),
            ("软件简称", "财务账单分析系统"),
            ("版本号", VERSION),
            ("软件作品类型", "应用软件"),
            ("软件类型", "Web 应用软件"),
            ("开发方式", "独立开发"),
            ("权利取得方式", "原始取得"),
            ("著作权人类型", "自然人"),
            ("著作权人", "【填写本人真实姓名】"),
            ("身份证件号码", "【填写本人身份证号码】"),
            ("国籍/地区", "中国"),
            ("软件完成日期", "【填写项目达到可运行 V1.0 状态的日期，例如 2026年05月21日】"),
            ("首次发表状态", "【如已公开上线，填写已发表；如仅个人测试，填写未发表】"),
            ("首次发表日期", "【已发表时填写首次上线/公开访问日期；未发表则不填或按系统要求选择未发表】"),
            ("首次发表地点", "【已发表时填写中国/具体城市或互联网；未发表则不填】"),
        ],
    ),
    (
        "二、开发与运行信息",
        [
            ("开发语言", "TypeScript、Python"),
            ("前端技术", "Next.js、React、Tailwind CSS、Recharts"),
            ("后端技术", "FastAPI、Uvicorn、SQLAlchemy、Alembic、Pandas"),
            ("数据库", "SQLite"),
            ("部署方式", "Docker Compose 本地部署；Sealos Kubernetes 云端部署"),
            ("客户端运行环境", "支持现代浏览器，包括 Chrome、Edge、Safari、Firefox 等"),
            ("服务端运行环境", "Python 运行环境、Docker 容器环境或 Sealos 云端容器环境"),
            ("硬件环境", "普通云服务器、个人电脑或支持容器运行的服务器环境"),
        ],
    ),
    (
        "三、软件功能简介",
        [
            ("功能概述", "本软件用于导入支付宝、微信等平台导出的账单文件，对交易记录进行自动解析、清洗、去重、分类、汇总、图表展示和 AI 消费分析，帮助用户进行个人或小规模经营场景下的收支管理。"),
            ("主要功能一", "用户注册、登录和身份认证。"),
            ("主要功能二", "支付宝 CSV、微信 XLSX/XLS 账单上传、解析和导入。"),
            ("主要功能三", "交易记录按订单号等字段去重，按月份归档管理。"),
            ("主要功能四", "按月份展示收入、支出、净额、分类汇总等统计指标。"),
            ("主要功能五", "通过分类占比图、每日趋势图展示消费结构和支出变化。"),
            ("主要功能六", "支持交易明细筛选、关键词搜索、自定义分类规则。"),
            ("主要功能七", "支持预算输入、上月对比和 AI 消费洞察流式输出。"),
            ("主要功能八", "支持 CSV 导出、浏览器打印 PDF、亮色/暗色主题切换和 PWA 使用。"),
        ],
    ),
    (
        "四、申请材料清单",
        [
            ("申请表", "在中国版权保护中心系统在线填写并生成。"),
            ("源程序鉴别材料", f"已生成：{SOFTWARE_NAME}{VERSION}_源程序鉴别材料.docx"),
            ("软件说明文档", f"已生成：{SOFTWARE_NAME}{VERSION}_用户使用说明书.docx"),
            ("身份证明材料", "个人申请需准备本人身份证正反面扫描件或复印件，按登记系统要求上传或提交。"),
            ("权属说明", "本项目为个人独立开发、原始取得；如登记系统要求，可在备注或说明中填写该表述。"),
        ],
    ),
    (
        "五、可用于申请表的简短说明",
        [
            ("软件用途", "用于个人及小规模账单数据管理、收支统计、消费结构分析和预算辅助决策。"),
            ("技术特点", "采用前后端分离 Web 架构，支持账单文件自动解析、数据库持久化、可视化图表展示、AI 流式分析和云端容器化部署。"),
            ("独创性说明", "软件围绕账单导入、解析清洗、月度统计、分类规则、图表展示和 AI 消费洞察等流程进行自主设计和编码实现，核心业务逻辑、前端交互界面、后端接口和数据处理流程均由申请人独立完成。"),
        ],
    ),
    (
        "六、提交前需本人确认的信息",
        [
            ("真实姓名", "【待填写】"),
            ("身份证号码", "【待填写】"),
            ("联系电话", "【待填写】"),
            ("联系地址", "【待填写】"),
            ("邮政编码", "【待填写】"),
            ("开发完成日期", "【待确认】"),
            ("是否已发表", "【待确认】"),
            ("首次发表日期及地点", "【已发表时填写】"),
        ],
    ),
]


def set_normal_style(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "宋体"
    normal.font.size = Pt(10.5)
    code = doc.styles.add_style("CodeBlock", 1)
    code.font.name = "Consolas"
    code.font.size = Pt(8)


def add_title(doc: Document, title: str, subtitle: str) -> None:
    p = doc.add_paragraph()
    p.alignment = 1
    r = p.add_run(title)
    r.bold = True
    r.font.size = Pt(18)
    p = doc.add_paragraph()
    p.alignment = 1
    r = p.add_run(subtitle)
    r.font.size = Pt(12)
    doc.add_paragraph()


def add_para(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(21)
    p.paragraph_format.line_spacing = 1.25
    p.add_run(text)


def add_heading(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(12)


def read_source(path: str) -> list[str]:
    full = ROOT / path
    text = full.read_text(encoding="utf-8")
    return text.splitlines()


def build_source_lines() -> list[str]:
    lines: list[str] = []
    for rel in SOURCE_FILES:
        lines.append(f"// ===== 文件：{rel} =====")
        for idx, line in enumerate(read_source(rel), 1):
            lines.append(f"{idx:04d}: {line}")
        lines.append("")
    return lines


def source_page_chunks(lines: list[str], per_page: int = 50, pages: int = 60) -> list[list[str]]:
    needed = per_page * pages
    if len(lines) <= needed:
        selected = lines
    else:
        half = needed // 2
        selected = lines[:half] + ["// ===== 以下为源程序后半部分节选 ====="] + lines[-(needed - half - 1):]
    return [selected[i : i + per_page] for i in range(0, len(selected), per_page)]


def generate_source_doc() -> None:
    lines = build_source_lines()
    chunks = source_page_chunks(lines)

    doc = Document()
    set_normal_style(doc)
    add_title(doc, f"{SOFTWARE_NAME}{VERSION}", "源程序鉴别材料")
    meta = [
        f"软件名称：{SOFTWARE_NAME}",
        f"版本号：{VERSION}",
        f"材料类型：源程序鉴别材料",
        f"整理日期：{TODAY}",
        "说明：本材料选取系统前端、后端核心业务源码，已排除依赖包、密钥、部署 Secret、缓存文件和真实用户数据。",
    ]
    for item in meta:
        doc.add_paragraph(item)
    doc.add_page_break()

    for page_no, chunk in enumerate(chunks, 1):
        header = doc.add_paragraph()
        header.add_run(f"第 {page_no} 页").bold = True
        for line in chunk:
            p = doc.add_paragraph(style="CodeBlock")
            p.paragraph_format.space_after = Pt(0)
            p.add_run(line.replace("\t", "    "))
        if page_no != len(chunks):
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    doc.save(OUT / f"{SOFTWARE_NAME}{VERSION}_源程序鉴别材料.docx")

    txt = OUT / f"{SOFTWARE_NAME}{VERSION}_源程序鉴别材料.txt"
    txt.write_text("\n".join(lines), encoding="utf-8")


def generate_manual_doc() -> None:
    doc = Document()
    set_normal_style(doc)
    add_title(doc, f"{SOFTWARE_NAME}{VERSION}", "用户使用说明书")
    for item in [
        f"软件名称：{SOFTWARE_NAME}",
        f"版本号：{VERSION}",
        "软件类型：Web 应用软件",
        "部署方式：本地 Docker Compose 或 Sealos 云端部署",
        f"编制日期：{TODAY}",
    ]:
        doc.add_paragraph(item)
    doc.add_page_break()

    for heading, paragraphs in MANUAL_SECTIONS:
        add_heading(doc, heading)
        for paragraph in paragraphs:
            add_para(doc, paragraph)

    doc.save(OUT / f"{SOFTWARE_NAME}{VERSION}_用户使用说明书.docx")

    md_lines = [f"# {SOFTWARE_NAME}{VERSION} 用户使用说明书", ""]
    for heading, paragraphs in MANUAL_SECTIONS:
        md_lines.extend([f"## {heading}", ""])
        for paragraph in paragraphs:
            md_lines.extend([paragraph, ""])
    (OUT / f"{SOFTWARE_NAME}{VERSION}_用户使用说明书.md").write_text(
        "\n".join(md_lines), encoding="utf-8"
    )


def generate_application_info_doc() -> None:
    doc = Document()
    set_normal_style(doc)
    add_title(doc, f"{SOFTWARE_NAME}{VERSION}", "软件著作权申请基础信息表")
    add_para(
        doc,
        "本表用于整理计算机软件著作权登记申请时需要填写的基础信息。已确认信息已直接填写；涉及申请人身份、日期、发表状态等需本人确认的信息以占位符标注。",
    )

    for heading, rows in APPLICATION_INFO_SECTIONS:
        add_heading(doc, heading)
        table = doc.add_table(rows=1, cols=2)
        table.style = "Table Grid"
        table.rows[0].cells[0].text = "项目"
        table.rows[0].cells[1].text = "内容"
        for key, value in rows:
            cells = table.add_row().cells
            cells[0].text = key
            cells[1].text = value
        doc.add_paragraph()

    doc.save(OUT / f"{SOFTWARE_NAME}{VERSION}_软著申请基础信息表.docx")

    md_lines = [f"# {SOFTWARE_NAME}{VERSION} 软件著作权申请基础信息表", ""]
    md_lines.append("本表用于整理计算机软件著作权登记申请时需要填写的基础信息。已确认信息已直接填写；涉及申请人身份、日期、发表状态等需本人确认的信息以占位符标注。")
    md_lines.append("")
    for heading, rows in APPLICATION_INFO_SECTIONS:
        md_lines.extend([f"## {heading}", "", "| 项目 | 内容 |", "|---|---|"])
        for key, value in rows:
            md_lines.append(f"| {key} | {value} |")
        md_lines.append("")
    (OUT / f"{SOFTWARE_NAME}{VERSION}_软著申请基础信息表.md").write_text(
        "\n".join(md_lines), encoding="utf-8"
    )


def main() -> None:
    OUT.mkdir(exist_ok=True)
    generate_source_doc()
    generate_manual_doc()
    generate_application_info_doc()


if __name__ == "__main__":
    main()
