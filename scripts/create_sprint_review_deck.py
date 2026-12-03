import argparse
import copy
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR
from pptx.util import Pt


STATE_ORDER = [
    "Completed",
    "Ready To Deploy",
    "Quality Assurance",
    "Code Review",
    "In Progress",
]

SECTION_SLIDES = {
    "SRM": 5,
    "User-Defined API": 6,
    "Automation & Scheduler": 7,
    "Object Models": 8,
    "Internal CI/CD": 9,
    "Others": 10,
}


def resolve_refs(value, registry=None):
    if registry is None:
        registry = {}
    if isinstance(value, dict):
        if "$id" in value:
            registry[value["$id"]] = value
        if "$ref" in value:
            return registry.get(value["$ref"], {})
        return {key: resolve_refs(item, registry) for key, item in value.items()}
    if isinstance(value, list):
        return [resolve_refs(item, registry) for item in value]
    return value


def state_key(status):
    try:
        return STATE_ORDER.index(status)
    except ValueError:
        return len(STATE_ORDER)


def product_for_task(task):
    project = (task.get("Project") or {}).get("Title") or ""
    labels = [
        label.get("Title", "")
        for label in task.get("Labels", [])
        if isinstance(label, dict)
    ]
    if project == "SLC-SE-DataMiner Solutions-IDP":
        return "IDP"
    if project.startswith("R&D "):
        return project[4:]
    for label in labels:
        if label.startswith("R&D "):
            return label[4:]
    return ""


def section_for_product(product):
    if product == "SRM":
        return "SRM"
    if product == "UD API":
        return "User-Defined API"
    if product == "Process Automation":
        return "Automation & Scheduler"
    if product == "Internal CI/CD":
        return "Internal CI/CD"
    if product == "Object Models":
        return "Object Models"
    return "Others"


def first_name(task):
    developer = (task.get("Developer") or {}).get("Name") or ""
    developer = developer or (task.get("Assignee") or {}).get("Name") or ""
    return developer.split()[0] if developer else ""


def task_values(task):
    release_note = task.get("ReleaseNote") or ""
    main_release = task.get("MainReleaseVersion") or ""
    return [
        str(task.get("ID") or ""),
        str(release_note),
        str(task.get("Title") or ""),
        str((task.get("Customer") or {}).get("Name") or ""),
        str(main_release).replace(";", "\n"),
        str(task.get("FeatureReleaseVersion") or ""),
        str(task.get("SlaLevel") or ""),
        str(task.get("Status") or ""),
        first_name(task),
        str((task.get("Project") or {}).get("Title") or ""),
    ]


def internal_ci_values(task):
    values = task_values(task)
    return [values[0], values[2], values[7], values[8], values[9]]


def copy_run_style(source_run, target_run):
    target_run.font.name = source_run.font.name
    target_run.font.size = source_run.font.size
    target_run.font.bold = source_run.font.bold
    target_run.font.italic = source_run.font.italic
    target_run.font.underline = source_run.font.underline
    if source_run.font.color.type is not None:
        target_run.font.color.rgb = source_run.font.color.rgb


def set_cell(cell, value, template_cell, hyperlink=None):
    cell.text = ""
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    source_paragraph = template_cell.text_frame.paragraphs[0]
    paragraph = cell.text_frame.paragraphs[0]
    paragraph.alignment = source_paragraph.alignment
    paragraph.level = source_paragraph.level
    run = paragraph.add_run()
    run.text = value
    if source_paragraph.runs:
        copy_run_style(source_paragraph.runs[0], run)
    if hyperlink:
        run.hyperlink.address = hyperlink
        run.font.color.rgb = RGBColor(0, 99, 177)
        run.font.underline = True


def populate_table(slide, tasks, values_for_task=task_values):
    table_shape = next(shape for shape in slide.shapes if shape.has_table)
    table = table_shape.table
    template_row = table.rows[1]
    template_cells = list(template_row.cells)
    template_xml = copy.deepcopy(template_row._tr)
    while len(table.rows) > 1:
        table._tbl.remove(table.rows[1]._tr)

    for task in tasks:
        values = values_for_task(task)
        table._tbl.append(copy.deepcopy(template_xml))
        row = table.rows[len(table.rows) - 1]
        row.height = template_row.height
        for index, value in enumerate(values):
            hyperlink = None
            if index == 0 and value:
                hyperlink = f"https://collaboration.dataminer.services/task/{value}"
            elif len(values) == 10 and index == 1 and value:
                hyperlink = f"https://collaboration.dataminer.services/releasenotes/{value}"
            set_cell(row.cells[index], value, template_cells[index], hyperlink)

    table_shape.height = sum(row.height for row in table.rows)


def update_title(slide, date_text):
    placeholder = None
    for shape in slide.shapes:
        if hasattr(shape, "text") and "Fri [DD Mon YYYY]" in shape.text:
            placeholder = shape
            break
    if placeholder is not None:
        placeholder.text = ""
        paragraph = placeholder.text_frame.paragraphs[0]
        run = paragraph.add_run()
        run.text = date_text
        run.font.name = "Inter"
        run.font.size = Pt(24)
        run.font.color.rgb = RGBColor(3, 7, 18)



def clear_update_labels(slide):
    for shape in slide.shapes:
        if hasattr(shape, "text") and shape.text.strip() == "TO BE UPDATED":
            shape.text = ""


def build(raw_path, starter_path, output_path, date_text):
    data = resolve_refs(json.loads(Path(raw_path).read_text(encoding="utf-8")))
    grouped = {section: [] for section in SECTION_SLIDES}
    for task in data:
        product = product_for_task(task)
        grouped[section_for_product(product)].append((task, product))

    for section in grouped:
        grouped[section].sort(
            key=lambda item: (state_key(item[0].get("Status") or ""),)
        )

    presentation = Presentation(starter_path)
    update_title(presentation.slides[1], date_text)
    for section, slide_number in SECTION_SLIDES.items():
        slide = presentation.slides[slide_number - 1]
        formatter = internal_ci_values if section == "Internal CI/CD" else task_values
        populate_table(slide, [task for task, _ in grouped[section]], formatter)
        clear_update_labels(slide)
    presentation.save(output_path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", required=True, type=Path)
    parser.add_argument("--starter", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--date", default="Fri 04 Dec")
    args = parser.parse_args()
    build(args.raw, args.starter, args.output, args.date)


if __name__ == "__main__":
    main()
