"""Qernel Learn: a members' community in a cohort (EC-14).

A cohort with `qernel_community` set opens on a wall where its members share
wins, insights and pictures and comment on each other's posts. It can also
hold coaching recordings and the cohort's live classes, and the customer
picks which of those tabs it shows (Robert 14.12).

Messages go only between a member and the site's shared inbox, never between
members (Robert 14.12: "Vi skal ikke være et nytt sosiale media heller").
Every coach sees the inbox and any of them can answer. "To everyone" is a
message in each member's own thread, mailed as a cohort announcement.

The doctypes are System Manager only. Everyone else comes through the calls
here, and each call checks the cohort itself: a member reads a cohort they are
enrolled in, staff are the cohort's authors (lms.lms.permissions). The one
exception is reading a post: its picture is a private File, and Frappe lets
someone open a private file only if they can read the document it is attached
to. So LMS Student may read Qernel Community Post, narrowed to the member's
own cohorts by `post_has_permission` and `post_query_conditions` below.
"""

from datetime import datetime

import frappe
from frappe import _
from frappe.utils import cint, getdate, nowdate

from lms.lms.permissions import can_author_batch, is_site_administrator
from lms.lms.utils import has_moderator_role

KINDS = ("win", "insight", "picture")
TABS = ("recordings", "live", "announcements", "info")
MAX_TEXT = 5000
PAGE = 30


# ------------------------------------------------------------------ access


def _community(batch: str):
	if not isinstance(batch, str) or not batch:
		frappe.throw(_("Choose a cohort."), frappe.ValidationError)
	row = frappe.db.get_value(
		"LMS Batch",
		batch,
		["name", "title", "qernel_community", *[f"qernel_tab_{t}" for t in TABS]],
		as_dict=True,
	)
	if not row or not row.qernel_community:
		frappe.throw(_("This cohort has no community."), frappe.DoesNotExistError)
	return row


def _enrolled(batch: str, user: str) -> bool:
	return bool(frappe.db.exists("LMS Batch Enrollment", {"batch": batch, "member": user}))


def _can_read(batch: str, user: str | None = None) -> bool:
	user = user or frappe.session.user
	if user == "Guest":
		return False
	return _enrolled(batch, user) or can_author_batch(batch, user=user)


def _require_member(batch: str):
	row = _community(batch)
	if not _can_read(batch):
		frappe.throw(_("Only members of this community can see it."), frappe.PermissionError)
	return row


def _require_staff(batch: str):
	row = _community(batch)
	if not can_author_batch(batch, user=frappe.session.user):
		frappe.throw(_("Only the community's coaches can do this."), frappe.PermissionError)
	return row


def _inbox_staff(user: str | None = None) -> bool:
	"""Who reads and answers the site's shared inbox: the site's administrators,
	Moderators and every instructor of a community cohort."""
	user = user or frappe.session.user
	if user == "Guest":
		return False
	if is_site_administrator(user) or has_moderator_role(user):
		return True
	return bool(
		frappe.db.sql(
			"""select 1 from `tabCourse Instructor` ci
			join `tabLMS Batch` b on b.name = ci.parent
			where ci.parenttype = 'LMS Batch' and ci.instructor = %s and b.qernel_community = 1
			limit 1""",
			user,
		)
	)


def _text(value, field: str, required: bool = True) -> str:
	value = (value or "").strip() if isinstance(value, str) else ""
	if required and not value:
		frappe.throw(_("Write something first."), frappe.ValidationError)
	if len(value) > MAX_TEXT:
		frappe.throw(_("{0} can be at most {1} characters.").format(_(field), MAX_TEXT))
	return value


def post_has_permission(doc, ptype="read", user=None):
	"""Read only, and only for the cohort's members and staff (see module doc)."""
	user = user or frappe.session.user
	if is_site_administrator(user):
		return True
	if ptype not in ("read", "select", "print"):
		return False
	batch = frappe.db.get_value(doc.doctype, doc.name, "batch") if not doc.is_new() else doc.get("batch")
	return bool(batch) and _can_read(batch, user)


def post_query_conditions(user=None):
	user = user or frappe.session.user
	if is_site_administrator(user) or has_moderator_role(user):
		return ""
	escaped = frappe.db.escape(user)
	return (
		"`tabQernel Community Post`.batch in (select batch from `tabLMS Batch Enrollment` "
		f"where member = {escaped}) or `tabQernel Community Post`.batch in (select parent from "
		f"`tabCourse Instructor` where parenttype = 'LMS Batch' and instructor = {escaped})"
	)


# ------------------------------------------------------------------ people


def _people(users) -> dict:
	users = list({u for u in users if u})
	if not users:
		return {}
	rows = frappe.get_all(
		"User", {"name": ["in", users]}, ["name", "full_name", "first_name", "user_image"]
	)
	return {
		r.name: {
			"name": r.first_name or r.full_name or "",
			"full_name": r.full_name or r.first_name or "",
			"image": r.user_image or "",
		}
		for r in rows
	}


# ------------------------------------------------------------------ the wall


@frappe.whitelist()
def community(batch: str) -> dict:
	"""Everything the cohort's community page shows on opening."""
	row = _require_member(batch)
	user = frappe.session.user
	staff = can_author_batch(batch, user=user)
	members = frappe.get_all(
		"LMS Batch Enrollment",
		{"batch": batch},
		["member", "creation"],
		order_by="creation desc",
	)
	people = _people([m.member for m in members[:8]])
	live = frappe.get_all(
		"LMS Live Class",
		{"batch_name": batch, "date": [">=", nowdate()]},
		["name", "title", "date", "time", "join_url"],
		order_by="date asc, time asc",
		limit=3,
	)
	latest = frappe.get_all(
		"Qernel Batch Recording",
		{"batch": batch},
		["name", "title", "thumbnail"],
		order_by="recorded_on desc, creation desc",
		limit=1,
	)
	return {
		"batch": {"name": row.name, "title": row.title},
		"tabs": {t: bool(row.get(f"qernel_tab_{t}")) for t in TABS},
		"is_staff": staff,
		"member_count": len(members),
		"faces": [people.get(m.member, {}) for m in members[:5]],
		"new_members": [
			{**people.get(m.member, {}), "joined": str(getdate(m.creation))} for m in members[:3]
		],
		"live": [
			{
				"title": l.title,
				"date": str(l.date),
				"time": str(l.time)[:5] if l.time else "",
				"join_url": l.join_url if (l.join_url or "").startswith("https://") else "",
			}
			for l in live
		],
		"latest_recording": latest[0] if latest else None,
		"posts": posts(batch),
	}


@frappe.whitelist()
def posts(batch: str, kind: str | None = None, before: str | None = None) -> list[dict]:
	"""The wall, pinned posts first, then the newest. `before` pages on by the
	creation time of the last post shown."""
	_require_member(batch)
	user = frappe.session.user
	filters = {"batch": batch}
	if kind in KINDS:
		filters["kind"] = kind
	if before:
		filters["creation"] = ["<", before]
	rows = frappe.get_all(
		"Qernel Community Post",
		filters,
		["name", "member", "kind", "content", "image", "pinned", "like_count", "comment_count", "creation"],
		order_by="pinned desc, creation desc",
		limit=PAGE,
	)
	names = [r.name for r in rows]
	comments = (
		frappe.get_all(
			"Qernel Community Comment",
			{"post": ["in", names]},
			["name", "post", "member", "content", "creation"],
			order_by="creation asc",
		)
		if names
		else []
	)
	liked = set(
		frappe.get_all("Qernel Community Like", {"post": ["in", names], "member": user}, pluck="post")
		if names
		else []
	)
	people = _people([r.member for r in rows] + [c.member for c in comments])
	by_post = {}
	for c in comments:
		by_post.setdefault(c.post, []).append(
			{
				"name": c.name,
				"author": people.get(c.member, {}),
				"content": c.content,
				"creation": str(c.creation),
				"mine": c.member == user,
			}
		)
	staff = can_author_batch(batch, user=user)
	return [
		{
			"name": r.name,
			"author": people.get(r.member, {}),
			"kind": r.kind,
			"content": r.content or "",
			"image": r.image or "",
			"pinned": bool(r.pinned),
			"likes": cint(r.like_count),
			"liked": r.name in liked,
			"comments": by_post.get(r.name, []),
			"creation": str(r.creation),
			"can_delete": staff or r.member == user,
		}
		for r in rows
	]


def _attach_image(file_url: str, post: str):
	"""The picture is uploaded before the post exists, as a private file only its
	uploader can open. Attaching it to the post opens it to the cohort."""
	if not file_url:
		return ""
	file = frappe.db.get_value(
		"File",
		{"file_url": file_url, "owner": frappe.session.user, "is_private": 1},
		["name", "attached_to_doctype"],
		as_dict=True,
	)
	if not file or (file.attached_to_doctype and file.attached_to_doctype != "Qernel Community Post"):
		frappe.throw(_("Upload the picture again."), frappe.ValidationError)
	frappe.db.set_value(
		"File",
		file.name,
		{"attached_to_doctype": "Qernel Community Post", "attached_to_name": post, "attached_to_field": "image"},
	)
	return file_url


@frappe.whitelist(methods=["POST"])
def add_post(batch: str, kind: str, content: str | None = None, image: str | None = None, pinned=0) -> dict:
	_require_member(batch)
	if kind not in KINDS:
		frappe.throw(_("Choose what kind of post this is."))
	text = _text(content, "Post", required=not image)
	doc = frappe.get_doc(
		{
			"doctype": "Qernel Community Post",
			"batch": batch,
			"member": frappe.session.user,
			"kind": "picture" if image and kind == "picture" else kind,
			"content": text,
			"pinned": 1 if cint(pinned) and can_author_batch(batch, user=frappe.session.user) else 0,
		}
	).insert(ignore_permissions=True)
	if image:
		doc.db_set("image", _attach_image(image, doc.name))
	return {"name": doc.name}


def _post(post: str):
	row = frappe.db.get_value("Qernel Community Post", post, ["name", "batch", "member"], as_dict=True)
	if not row:
		frappe.throw(_("The post is gone."), frappe.DoesNotExistError)
	return row


@frappe.whitelist(methods=["POST"])
def add_comment(post: str, content: str) -> dict:
	row = _post(post)
	_require_member(row.batch)
	doc = frappe.get_doc(
		{
			"doctype": "Qernel Community Comment",
			"post": row.name,
			"member": frappe.session.user,
			"content": _text(content, "Comment"),
		}
	).insert(ignore_permissions=True)
	_recount(row.name)
	return {"name": doc.name}


@frappe.whitelist(methods=["POST"])
def toggle_like(post: str) -> dict:
	row = _post(post)
	_require_member(row.batch)
	user = frappe.session.user
	existing = frappe.db.get_value("Qernel Community Like", {"post": row.name, "member": user})
	if existing:
		frappe.delete_doc("Qernel Community Like", existing, ignore_permissions=True, force=True)
	else:
		frappe.get_doc({"doctype": "Qernel Community Like", "post": row.name, "member": user}).insert(
			ignore_permissions=True
		)
	likes = _recount(row.name)
	return {"liked": not existing, "likes": likes}


def _recount(post: str) -> int:
	likes = frappe.db.count("Qernel Community Like", {"post": post})
	frappe.db.set_value(
		"Qernel Community Post",
		post,
		{"like_count": likes, "comment_count": frappe.db.count("Qernel Community Comment", {"post": post})},
		update_modified=False,
	)
	return likes


@frappe.whitelist(methods=["POST"])
def pin_post(post: str, pinned) -> dict:
	row = _post(post)
	_require_staff(row.batch)
	frappe.db.set_value("Qernel Community Post", row.name, "pinned", 1 if cint(pinned) else 0)
	return {"pinned": bool(cint(pinned))}


@frappe.whitelist(methods=["POST"])
def delete_post(post: str) -> dict:
	row = _post(post)
	_require_member(row.batch)
	if row.member != frappe.session.user and not can_author_batch(row.batch, user=frappe.session.user):
		frappe.throw(_("You can only delete your own posts."), frappe.PermissionError)
	for name in frappe.get_all("Qernel Community Comment", {"post": row.name}, pluck="name"):
		frappe.delete_doc("Qernel Community Comment", name, ignore_permissions=True, force=True)
	for name in frappe.get_all("Qernel Community Like", {"post": row.name}, pluck="name"):
		frappe.delete_doc("Qernel Community Like", name, ignore_permissions=True, force=True)
	# The picture goes with the post (delete_doc removes attached files).
	frappe.delete_doc("Qernel Community Post", row.name, ignore_permissions=True, force=True)
	return {"deleted": True}


@frappe.whitelist(methods=["POST"])
def delete_comment(comment: str) -> dict:
	row = frappe.db.get_value("Qernel Community Comment", comment, ["name", "post", "member"], as_dict=True)
	if not row:
		return {"deleted": True}
	batch = _post(row.post).batch
	_require_member(batch)
	if row.member != frappe.session.user and not can_author_batch(batch, user=frappe.session.user):
		frappe.throw(_("You can only delete your own comments."), frappe.PermissionError)
	frappe.delete_doc("Qernel Community Comment", row.name, ignore_permissions=True, force=True)
	_recount(row.post)
	return {"deleted": True}


@frappe.whitelist(methods=["POST"])
def set_tabs(batch: str, tabs) -> dict:
	"""The tabs the cohort shows besides Community, which always shows."""
	_require_staff(batch)
	tabs = frappe.parse_json(tabs) if isinstance(tabs, str) else (tabs or {})
	values = {f"qernel_tab_{t}": 1 if tabs.get(t) else 0 for t in TABS if t in tabs}
	if values:
		frappe.db.set_value("LMS Batch", batch, values)
	return {t: bool(frappe.db.get_value("LMS Batch", batch, f"qernel_tab_{t}")) for t in TABS}


# ------------------------------------------------------------------ recordings


@frappe.whitelist()
def recordings(batch: str) -> list[dict]:
	"""Recordings play from a video host through their embed address; the files
	never sit on the portal's server."""
	row = _require_member(batch)
	if not row.qernel_tab_recordings and not can_author_batch(batch, user=frappe.session.user):
		return []
	return frappe.get_all(
		"Qernel Batch Recording",
		{"batch": batch},
		["name", "title", "recorded_on", "kind", "duration_minutes", "embed_url", "thumbnail"],
		order_by="recorded_on desc, creation desc",
	)


def _day(value: str | None):
	"""A date typed as DD.MM.YYYY (how the form asks for it), or today."""
	if not value or not str(value).strip():
		return getdate(nowdate())
	value = str(value).strip()
	try:
		return datetime.strptime(value, "%d.%m.%Y").date()
	except ValueError:
		pass
	try:
		# ISO dates from scripts and the desk.
		return datetime.strptime(value, "%Y-%m-%d").date()
	except ValueError:
		frappe.throw(_("Write the date as DD.MM.YYYY."))


@frappe.whitelist(methods=["POST"])
def add_recording(
	batch: str,
	title: str,
	embed_url: str,
	recorded_on: str | None = None,
	kind: str | None = None,
	duration_minutes=None,
	thumbnail: str | None = None,
) -> dict:
	_require_staff(batch)
	if not isinstance(embed_url, str) or not embed_url.startswith("https://"):
		frappe.throw(_("The video address must start with https://."))
	doc = frappe.get_doc(
		{
			"doctype": "Qernel Batch Recording",
			"batch": batch,
			"title": _text(title, "Title"),
			"embed_url": embed_url.strip(),
			"recorded_on": _day(recorded_on),
			"kind": _text(kind, "Kind", required=False)[:140],
			"duration_minutes": cint(duration_minutes) or None,
			"thumbnail": thumbnail or None,
		}
	).insert(ignore_permissions=True)
	return {"name": doc.name}


@frappe.whitelist(methods=["POST"])
def delete_recording(recording: str) -> dict:
	batch = frappe.db.get_value("Qernel Batch Recording", recording, "batch")
	if batch:
		_require_staff(batch)
		frappe.delete_doc("Qernel Batch Recording", recording, ignore_permissions=True, force=True)
	return {"deleted": True}


# ------------------------------------------------------------------ messages


def _message_rows(member: str) -> list[dict]:
	rows = frappe.get_all(
		"Qernel Message",
		{"member": member},
		["name", "sender", "from_staff", "content", "broadcast", "creation"],
		order_by="creation asc",
		limit=500,
	)
	people = _people([r.sender for r in rows])
	return [
		{
			"name": r.name,
			"from_staff": bool(r.from_staff),
			"sender": people.get(r.sender, {}).get("name", ""),
			"content": r.content,
			"to_all": bool(r.broadcast),
			"creation": str(r.creation),
		}
		for r in rows
	]


@frappe.whitelist()
def my_messages() -> dict:
	"""The signed-in member's own thread with the site's inbox."""
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Log in first."), frappe.PermissionError)
	frappe.db.sql(
		"update `tabQernel Message` set read_by_member = 1 where member = %s and from_staff = 1 and read_by_member = 0",
		user,
	)
	return {"inbox_name": _inbox_name(), "messages": _message_rows(user)}


@frappe.whitelist()
def unread() -> dict:
	"""For the menu: unread messages, and whether this person has a community."""
	user = frappe.session.user
	if user == "Guest":
		return {"messages": 0, "communities": []}
	staff = _inbox_staff(user)
	count = (
		frappe.db.count("Qernel Message", {"from_staff": 0, "read_by_staff": 0})
		if staff
		else frappe.db.count("Qernel Message", {"member": user, "from_staff": 1, "read_by_member": 0})
	)
	joined = frappe.get_all("LMS Batch Enrollment", {"member": user}, pluck="batch")
	communities = frappe.get_all(
		"LMS Batch",
		{"qernel_community": 1, "name": ["in", joined or [""]]},
		["name", "title"],
		order_by="creation desc",
	)
	if staff and not communities:
		communities = frappe.get_all(
			"LMS Batch", {"qernel_community": 1}, ["name", "title"], order_by="creation desc", limit=10
		)
	return {"messages": count, "communities": communities, "inbox": staff}


def _member_may_message(user: str) -> bool:
	return bool(
		frappe.db.sql(
			"""select 1 from `tabLMS Batch Enrollment` e join `tabLMS Batch` b on b.name = e.batch
			where e.member = %s and b.qernel_community = 1 limit 1""",
			user,
		)
	)


@frappe.whitelist(methods=["POST"])
def send_message(content: str, member: str | None = None) -> dict:
	"""A member writes to the inbox (no `member`), or a coach answers `member`."""
	user = frappe.session.user
	text = _text(content, "Message")
	if member and member != user:
		if not _inbox_staff(user):
			frappe.throw(_("Messages go to the coaches."), frappe.PermissionError)
		if not frappe.db.exists("User", member):
			frappe.throw(_("No such member."), frappe.DoesNotExistError)
		doc = _message(member, user, text, from_staff=1)
		_mail_member(member, text)
		frappe.db.sql(
			"update `tabQernel Message` set read_by_staff = 1 where member = %s and from_staff = 0",
			member,
		)
	else:
		if not _member_may_message(user):
			frappe.throw(_("Messages are for community members."), frappe.PermissionError)
		doc = _message(user, user, text, from_staff=0)
		_mail_inbox(user, text)
	return {"name": doc.name}


def _message(member: str, sender: str, text: str, from_staff: int, broadcast: str = "", batch=None):
	return frappe.get_doc(
		{
			"doctype": "Qernel Message",
			"member": member,
			"sender": sender,
			"from_staff": from_staff,
			"content": text,
			"broadcast": broadcast or None,
			"batch": batch,
			"read_by_member": 0 if from_staff else 1,
			"read_by_staff": 1 if from_staff else 0,
		}
	).insert(ignore_permissions=True)


@frappe.whitelist()
def inbox() -> dict:
	"""The shared inbox: one row per member, newest first, with the unread count."""
	if not _inbox_staff():
		frappe.throw(_("Only the coaches read the inbox."), frappe.PermissionError)
	rows = frappe.db.sql(
		"""select member, max(creation) as last,
			sum(case when from_staff = 0 and read_by_staff = 0 then 1 else 0 end) as unread
		from `tabQernel Message` where broadcast is null or from_staff = 0
		group by member order by last desc limit 200""",
		as_dict=True,
	)
	people = _people([r.member for r in rows])
	out = []
	for r in rows:
		last = frappe.get_all(
			"Qernel Message",
			{"member": r.member, "broadcast": ["is", "not set"]},
			["content", "from_staff"],
			order_by="creation desc",
			limit=1,
		)
		out.append(
			{
				"member": r.member,
				"person": people.get(r.member, {}),
				"last": str(r.last),
				"unread": cint(r.unread),
				"preview": (last[0].content if last else "")[:140],
			}
		)
	broadcasts = frappe.db.sql(
		"""select broadcast, max(content) as content, max(creation) as last, count(*) as sent
		from `tabQernel Message` where broadcast is not null group by broadcast
		order by last desc limit 20""",
		as_dict=True,
	)
	return {"threads": out, "broadcasts": [dict(b, last=str(b.last)) for b in broadcasts]}


@frappe.whitelist()
def thread(member: str) -> dict:
	if not _inbox_staff():
		frappe.throw(_("Only the coaches read the inbox."), frappe.PermissionError)
	frappe.db.sql(
		"update `tabQernel Message` set read_by_staff = 1 where member = %s and from_staff = 0",
		member,
	)
	return {"person": _people([member]).get(member, {}), "messages": _message_rows(member)}


@frappe.whitelist(methods=["POST"])
def send_to_all(batch: str, content: str, email=1) -> dict:
	"""A message from the coaches into every member's thread, and by email."""
	row = _require_staff(batch)
	text = _text(content, "Message")
	members = frappe.get_all("LMS Batch Enrollment", {"batch": batch}, pluck="member")
	if not members:
		frappe.throw(_("No members in this community yet."))
	broadcast = frappe.generate_hash(length=12)
	user = frappe.session.user
	for member in members:
		_message(member, user, text, from_staff=1, broadcast=broadcast, batch=batch)
	if cint(email):
		from lms.lms.api import send_batch_announcement

		send_batch_announcement(
			batch,
			_("New message in {0}").format(row.title),
			frappe.utils.escape_html(text).replace("\n", "<br>"),
			_inbox_address() or frappe.session.user,
		)
	return {"sent": len(members)}


# ------------------------------------------------------------------ email


def _inbox_name() -> str:
	return frappe.db.get_single_value("Website Settings", "app_name") or frappe.local.site


def _inbox_address() -> str:
	"""The customer's own inbox: the reply-to address on the site's sending
	account (lms/qernel_site.py sets it when the site is made)."""
	account = frappe.db.get_value("Email Account", {"default_outgoing": 1}, "name")
	if not account:
		return ""
	return (
		frappe.db.get_value(
			"Reply To Address",
			{"parent": account, "parenttype": "Email Account", "parentfield": "reply_to_addresses"},
			"email",
		)
		or ""
	)


def _portal_link(path: str) -> str:
	return frappe.utils.get_url(f"/lms/{path}")


def _mail_inbox(member: str, text: str):
	to = _inbox_address()
	if not to:
		return
	who = _people([member]).get(member, {}).get("full_name") or member
	frappe.sendmail(
		recipients=[to],
		subject=_("New message from {0}").format(who),
		message=(
			f"<p>{frappe.utils.escape_html(text).replace(chr(10), '<br>')}</p>"
			f'<p><a href="{_portal_link("inbox")}">{_("Answer in the inbox")}</a></p>'
		),
		reference_doctype="User",
		reference_name=member,
	)


def _mail_member(member: str, text: str):
	frappe.sendmail(
		recipients=[member],
		subject=_("New message from {0}").format(_inbox_name()),
		message=(
			f"<p>{frappe.utils.escape_html(text).replace(chr(10), '<br>')}</p>"
			f'<p><a href="{_portal_link("messages")}">{_("Read and answer")}</a></p>'
		),
		reply_to=_inbox_address() or None,
	)
