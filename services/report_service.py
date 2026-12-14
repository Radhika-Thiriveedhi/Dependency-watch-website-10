"""Report generation and export service (HTML context, CSV, JSON, PDF, and Chart PNG)."""

from __future__ import annotations

import csv
import json
from xml.sax.saxutils import escape as xml_escape
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app

from extensions import db
from models.dependency import Dependency
from models.milestone import Milestone
from models.project import Project
from models.task import Task
from services.risk_analysis import run_project_risk_analysis
from utils.helpers import sanitize_csv_cell, slugify_identifier


def build_project_report_data(project_id: int) -> dict | None:
    """Assemble full analytical dataset for a project report."""
    project = db.session.get(Project, project_id)
    if not project:
        return None

    analysis = run_project_risk_analysis(project_id, persist=True, sync_blocks=False)
    tasks = Task.query.filter_by(project_id=project_id).order_by(Task.start_date, Task.id).all()
    dependencies = Dependency.query.filter_by(project_id=project_id).all()
    milestones = Milestone.query.filter_by(project_id=project_id).order_by(Milestone.target_date).all()

    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "project": project,
        "tasks": tasks,
        "dependencies": dependencies,
        "milestones": milestones,
        "analysis": analysis,
    }


def sanitize_pdf_text(value) -> str:
    """Escape XML-significant characters before ReportLab Paragraph rendering."""
    if value is None:
        return ""
    return xml_escape(str(value))


def build_export_filename(project_code: str, project_id: int, suffix: str) -> str:
    """Return deterministic path-safe artifact filename for downloads."""
    slug = slugify_identifier(project_code, fallback=f"proj-{project_id}")
    return f"dependencywatch_{slug}_{int(project_id)}_{suffix}"


def _export_paths() -> tuple[Path, Path]:
    reports_dir = Path(current_app.config["EXPORT_REPORTS_DIR"])
    charts_dir = Path(current_app.config["EXPORT_CHARTS_DIR"])
    reports_dir.mkdir(parents=True, exist_ok=True)
    charts_dir.mkdir(parents=True, exist_ok=True)
    return reports_dir, charts_dir


def export_project_csv(project_id: int) -> Path | None:
    """Export project tasks, critical path float, and risk scores to CSV."""
    data = build_project_report_data(project_id)
    if not data:
        return None
    reports_dir, _ = _export_paths()
    out_path = reports_dir / f"dependencywatch_project_{project_id}_report.csv"

    cpm_metrics = data["analysis"]["critical_path"].get("task_metrics", {})
    risk_map = data["analysis"]["task_risk_map"]

    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "Code",
                "Task Title",
                "Status",
                "Priority",
                "Assignee",
                "Start Date",
                "Due Date",
                "Duration (Days)",
                "Total Float (Days)",
                "Critical Path",
                "Risk Level",
                "Risk Score",
                "Risk Factors",
            ]
        )
        for t in data["tasks"]:
            m = cpm_metrics.get(t.id, {})
            r = risk_map.get(t.id, {})
            writer.writerow(
                [
                    sanitize_csv_cell(t.task_code),
                    sanitize_csv_cell(t.title),
                    sanitize_csv_cell(t.status),
                    sanitize_csv_cell(t.priority),
                    sanitize_csv_cell(t.assignee.name if t.assignee else "Unassigned"),
                    t.start_date.isoformat() if t.start_date else "",
                    t.due_date.isoformat() if t.due_date else "",
                    t.duration,
                    m.get("total_float", 0),
                    "Yes" if m.get("is_critical") else "No",
                    sanitize_csv_cell(r.get("level", "low")),
                    r.get("score", 0),
                    sanitize_csv_cell("; ".join(r.get("reasons", []))),
                ]
            )
    return out_path


def export_project_json(project_id: int) -> Path | None:
    """Export complete dependency, schedule, and risk telemetry to JSON."""
    data = build_project_report_data(project_id)
    if not data:
        return None
    reports_dir, _ = _export_paths()
    out_path = reports_dir / f"dependencywatch_project_{project_id}_audit.json"

    analysis = data["analysis"]
    payload = {
        "generated_at": data["generated_at"],
        "project": data["project"].to_dict(),
        "health_score": analysis["health_score"],
        "overall_risk_level": analysis["overall_risk_level"],
        "forecast_completion_date": analysis["schedule"]["forecast_completion_date"],
        "deadline_slip_days": analysis["schedule"]["deadline_slip_days"],
        "cycles": analysis["cycles"]["cycles"],
        "critical_path": analysis["critical_path"]["critical_path"],
        "tasks": [t.to_dict() for t in data["tasks"]],
        "dependencies": [d.to_dict() for d in data["dependencies"]],
        "milestones": [m.to_dict() for m in data["milestones"]],
        "risks": analysis["risks"],
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return out_path


def export_risk_chart_png(project_id: int) -> Path | None:
    """Render a non-blue warm-stone & forest/terracotta risk chart PNG to exports/charts/."""
    data = build_project_report_data(project_id)
    if not data:
        return None

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    _, charts_dir = _export_paths()
    out_path = charts_dir / f"project_{project_id}_risk_chart.png"

    tasks = data["tasks"][:12]
    risk_map = data["analysis"]["task_risk_map"]

    fig, ax = plt.subplots(figsize=(8.4, 4.4), dpi=130)
    fig.patch.set_facecolor("#F6F4EF")
    ax.set_facecolor("#FFFFFF")

    if tasks:
        labels = [t.title[:24] + ("..." if len(t.title) > 24 else "") for t in reversed(tasks)]
        scores = [risk_map.get(t.id, {}).get("score", 0) for t in reversed(tasks)]
        colors = []
        for s in scores:
            if s >= 80:
                colors.append("#9E2A2B")
            elif s >= 55:
                colors.append("#B84A2E")
            elif s >= 30:
                colors.append("#C47D18")
            else:
                colors.append("#1F5E43")

        bars = ax.barh(labels, scores, color=colors, height=0.62, edgecolor="#1F211E", linewidth=0.5)
        ax.set_xlim(0, 108)
        ax.set_xlabel("Dependency Risk Score (0 - 100)", color="#2B2D2A", fontsize=9, fontweight="bold")
        ax.set_title(
            f"{data['project'].name} — Task Exposure Radar",
            color="#1F211E",
            fontsize=11,
            fontweight="bold",
            pad=10,
        )
        ax.grid(axis="x", linestyle="--", alpha=0.45, color="#D4CFC4")
        ax.tick_params(colors="#2B2D2A", labelsize=8.5)
        for bar, val in zip(bars, scores):
            ax.text(
                min(102, val + 1.8),
                bar.get_y() + bar.get_height() / 2,
                f"{val:.0f}",
                va="center",
                fontsize=8,
                color="#1F211E",
                fontweight="bold",
            )
    else:
        ax.text(0.5, 0.5, "No tasks available to chart", ha="center", va="center", color="#636059")
        ax.axis("off")

    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("bottom", "left"):
        ax.spines[spine].set_color("#D4CFC4")

    plt.tight_layout()
    fig.savefig(out_path, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_path


def export_project_pdf(project_id: int) -> Path | None:
    """Generate a printable PDF risk & dependency audit report using ReportLab (non-blue theme)."""
    data = build_project_report_data(project_id)
    if not data:
        return None

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    reports_dir, _ = _export_paths()
    out_path = reports_dir / f"dependencywatch_project_{project_id}_risk_report.pdf"
    chart_path = export_risk_chart_png(project_id)

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
    )

    styles = getSampleStyleSheet()
    ink = colors.HexColor("#1F211E")
    pine = colors.HexColor("#1F5E43")
    terracotta = colors.HexColor("#B84A2E")
    stone_bg = colors.HexColor("#F6F4EF")
    border_col = colors.HexColor("#D8D3C8")

    title_style = ParagraphStyle(
        "DWTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=ink,
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "DWSub",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#5C5952"),
        spaceAfter=12,
    )
    h2_style = ParagraphStyle(
        "DWH2",
        parent=styles["Heading2"],
        fontSize=12.5,
        textColor=pine,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "DWBody",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=ink,
        leading=13,
    )

    project = data["project"]
    analysis = data["analysis"]
    schedule = analysis["schedule"]

    story = [
        Paragraph(f"DependencyWatch Audit: {sanitize_pdf_text(project.name)} ({sanitize_pdf_text(project.code)})", title_style),
        Paragraph(
            f"Generated {data['generated_at']} &bull; Planned Deadline: {project.deadline.isoformat()} "
            f"&bull; Forecast Completion: {schedule['forecast_completion_date'] or '—'} "
            f"&bull; Health Index: {analysis['health_score']}/100 ({analysis['overall_risk_level'].upper()})",
            sub_style,
        ),
    ]

    summary_rows = [
        ["Metric", "Value", "Metric", "Value"],
        [
            "Total Tasks",
            str(len(data["tasks"])),
            "Dependencies",
            str(len(data["dependencies"])),
        ],
        [
            "Critical Risks",
            str(analysis["critical_count"]),
            "High Risks",
            str(analysis["high_count"]),
        ],
        [
            "Blocked Tasks",
            str(len(analysis["blocked_tasks"])),
            "Bottleneck Tasks",
            str(len(analysis["bottlenecks"])),
        ],
        [
            "Deadline Slip",
            f"{schedule['deadline_slip_days']} days",
            "Critical Path Length",
            f"{analysis['critical_path']['project_duration_days']} days",
        ],
    ]
    summary_table = Table(summary_rows, colWidths=[1.6 * inch, 1.8 * inch, 1.6 * inch, 1.8 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), pine),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 1), (-1, -1), stone_bg),
                ("GRID", (0, 0), (-1, -1), 0.5, border_col),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(summary_table)
    story.append(Spacer(1, 10))

    if chart_path and chart_path.exists():
        story.append(Image(str(chart_path), width=6.8 * inch, height=3.55 * inch))
        story.append(Spacer(1, 8))

    story.append(Paragraph("Detected Risks & Mitigation Guidance", h2_style))
    if analysis["risks"]:
        risk_rows = [["Severity", "Type", "Description", "Impact"]]
        for r in analysis["risks"][:18]:
            risk_rows.append(
                [
                    r["risk_level"].upper(),
                    r["risk_type"].replace("_", " ").title(),
                    Paragraph(sanitize_pdf_text(r["description"]), body_style),
                    f"{r['impact_score']:.0f}/100",
                ]
            )
        risk_table = Table(risk_rows, colWidths=[0.85 * inch, 1.35 * inch, 3.9 * inch, 0.7 * inch])
        risk_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), ink),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("GRID", (0, 0), (-1, -1), 0.5, border_col),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, stone_bg]),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(risk_table)
    else:
        story.append(Paragraph("No active dependency or schedule risks detected.", body_style))

    story.append(Paragraph("Critical Path Sequence", h2_style))
    cp_list = analysis["critical_path"]["critical_path"]
    if cp_list:
        chain = " &rarr; ".join(f"{sanitize_pdf_text(item['title'])} ({item['duration']}d)" for item in cp_list)
        story.append(Paragraph(chain, body_style))
    else:
        story.append(Paragraph("No critical path sequence computed.", body_style))

    if analysis["cycles"]["has_cycle"]:
        story.append(Paragraph("Circular Dependency Warning", h2_style))
        for cyc in analysis["cycles"]["cycles"]:
            story.append(
                Paragraph(
                    f"<font color='#9E2A2B'><b>Loop:</b></font> {sanitize_pdf_text(cyc['description'])}",
                    body_style,
                )
            )
            story.append(Spacer(1, 4))

    if not analysis["risks"] and not analysis["cycles"]["has_cycle"]:
        story.append(Spacer(1, 4))
        story.append(Paragraph("Schedule health is stable.", body_style))

    # Build PDF
    doc.build(story)
    return out_path
