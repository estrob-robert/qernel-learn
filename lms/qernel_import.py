"""Qernel Learn: a customer's courses brought over from Kajabi (EC-8).

Kajabi's API gives a course's outline, not its content: the course with its
title, description and picture, its modules and their lessons, in order.
Lesson text, videos and downloads are not in it, so they are added in Learn
afterwards. Qernel's session extracts the outline to one JSON file per
course, with the pictures beside it in `images/`.

This makes the course in Learn as a draft (unpublished), with a chapter per
module and the lessons in Kajabi's order. Every course, chapter and lesson
keeps its Kajabi id in `qernel_kajabi_id`, so a customer's Kajabi purchases
can be matched to the course, and the import can run again: what exists
already is left as it is, also if it was edited in Learn since, and only
what is missing is added. Modules and lessons that are drafts in Kajabi are
left out, since no buyer saw them.

Run on the server, as Administrator:
    bench --site <site> execute lms.qernel_import.kajabi_course \
        --kwargs '{"path": "/tmp/kajabi/2149492370.json", "instructor": "coach@example.com"}'
"""

import json
import os

import frappe
from frappe import _

FIELD = "qernel_kajabi_id"


def kajabi_course(path: str, instructor: str) -> dict:
	if frappe.session.user != "Administrator":
		frappe.throw(_("Only Administrator imports courses."), frappe.PermissionError)
	if not frappe.db.exists("User", instructor):
		frappe.throw(_("{0} is not a user.").format(instructor), frappe.DoesNotExistError)
	with open(path, encoding="utf-8") as f:
		data = json.load(f)

	made = {"new_course": 0, "chapters": 0, "lessons": 0, "skipped_drafts": 0}
	course = frappe.db.get_value("LMS Course", {FIELD: str(data["kajabiId"])}, "name")
	if not course:
		course = _new_course(data, instructor, os.path.dirname(path))
		made["new_course"] = 1

	for module in data.get("modules") or []:
		if not module.get("published"):
			made["skipped_drafts"] += 1 + len(module.get("lessons") or [])
			continue
		chapter = frappe.db.get_value("Course Chapter", {FIELD: str(module["kajabiId"]), "course": course}, "name")
		if not chapter:
			chapter = _new_chapter(course, module)
			made["chapters"] += 1
		for lesson in module.get("lessons") or []:
			if not lesson.get("published"):
				made["skipped_drafts"] += 1
				continue
			if frappe.db.exists("Course Lesson", {FIELD: str(lesson["kajabiId"]), "course": course}):
				continue
			_new_lesson(course, chapter, lesson)
			made["lessons"] += 1

	# The course card counts its lessons; Learn recounts when a chapter is saved,
	# and the lessons here are added after their chapter.
	from lms.lms.utils import get_lesson_count

	frappe.db.set_value("LMS Course", course, "lessons", get_lesson_count(course))
	frappe.db.commit()
	return {"course": course, **made}


def _new_course(data: dict, instructor: str, folder: str) -> str:
	description = (data.get("description") or "").strip() or data["title"]
	doc = frappe.get_doc(
		{
			"doctype": "LMS Course",
			"title": data["title"].strip(),
			"short_introduction": description,
			"description": f"<p>{frappe.utils.escape_html(description)}</p>",
			"instructors": [{"instructor": instructor}],
			"published": 0,
			FIELD: str(data["kajabiId"]),
		}
	).insert()

	# The picture was downloaded next to the outline, because Kajabi's links expire.
	picture = data.get("imageFile")
	if picture:
		local = os.path.join(folder, "images", os.path.basename(picture))
		if os.path.exists(local):
			with open(local, "rb") as f:
				file = frappe.get_doc(
					{
						"doctype": "File",
						"file_name": f"{doc.name}{os.path.splitext(local)[1]}",
						"content": f.read(),
						"is_private": 0,
						"attached_to_doctype": "LMS Course",
						"attached_to_name": doc.name,
						"attached_to_field": "image",
					}
				).save()
			frappe.db.set_value("LMS Course", doc.name, "image", file.file_url)
	return doc.name


def _new_chapter(course: str, module: dict) -> str:
	chapter = frappe.get_doc(
		{
			"doctype": "Course Chapter",
			"title": module["title"].strip(),
			"course": course,
			FIELD: str(module["kajabiId"]),
		}
	).insert()
	course_doc = frappe.get_doc("LMS Course", course)
	course_doc.append("chapters", {"chapter": chapter.name})
	course_doc.save()
	return chapter.name


def _new_lesson(course: str, chapter: str, lesson: dict) -> str:
	doc = frappe.get_doc(
		{
			"doctype": "Course Lesson",
			"title": lesson["title"].strip(),
			"chapter": chapter,
			"course": course,
			FIELD: str(lesson["kajabiId"]),
		}
	).insert()
	frappe.get_doc(
		{
			"doctype": "Lesson Reference",
			"lesson": doc.name,
			"idx": frappe.db.count("Lesson Reference", {"parent": chapter}) + 1,
			"parent": chapter,
			"parenttype": "Course Chapter",
			"parentfield": "lessons",
		}
	).insert()
	return doc.name
