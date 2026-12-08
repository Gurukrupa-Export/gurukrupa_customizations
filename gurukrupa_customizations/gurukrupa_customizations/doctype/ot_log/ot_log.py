# Copyright (c) 2023, 8848 Digital LLP and contributors
# For license information, please see license.txt

from datetime import timedelta

import frappe
from frappe.model.document import Document
from frappe.utils import getdate

from gke_customization.gke_hrms.doctype.monthly_in_out_log.monthly_in_out_log import (
	refresh_monthly_in_out_logs,
)
from gke_customization.gke_hrms.ot_resolver import RES_AUTO_OT, RES_PENDING


class OTLog(Document):
	def after_insert(self):
		self.update_monthly_in_out_log()

	def after_delete(self):
		self.update_monthly_in_out_log()

	def update_monthly_in_out_log(self):
		"""Refresh the day's Monthly In-Out Log after this OT Log is created, changed, cancelled or deleted."""
		if not self.employee or not self.attendance_date:
			return

		attendance_date = getdate(self.attendance_date)
		try:
			attendance_name = frappe.db.get_value(
				"Attendance",
				{
					"employee": self.employee,
					"company": self.company,
					"attendance_date": attendance_date,
					"docstatus": ["<", 2],
				},
				"name",
			)
			if attendance_name:
				refresh_monthly_in_out_logs([attendance_name])

			self.clear_ot_from_monthly_in_out_log(attendance_date)
		except Exception:
			frappe.log_error(
				title="Monthly In-Out Log Update Error - OT Log",
				message=frappe.get_traceback(),
				reference_doctype=self.doctype,
				reference_name=self.name,
			)

	def clear_ot_from_monthly_in_out_log(self, attendance_date):
		"""Remove OT hours and the Approved OT resolution once the day has no active OT Log left."""
		mil = frappe.db.get_value(
			"Monthly In-Out Log",
			{
				"employee": self.employee,
				"company": self.company,
				"attendance_date": attendance_date,
				"docstatus": ["<", 2],
			},
			["name", "ot_hrs", "resolution_status", "punch_error"],
			as_dict=True,
		)
		if not mil:
			return

		active_ot_logs = frappe.get_all(
			"OT Log",
			filters={
				"employee": self.employee,
				"attendance_date": attendance_date,
				"is_cancelled": 0,
			},
			pluck="allow",
		)

		updates = {}
		if not active_ot_logs and mil.ot_hrs:
			updates["ot_hrs"] = timedelta(0)

		if mil.resolution_status == RES_AUTO_OT and not any(active_ot_logs):
			updates["resolution_status"] = RES_PENDING if mil.punch_error else ""
			updates["resolution_remarks"] = ""

		if updates:
			frappe.db.set_value("Monthly In-Out Log", mil.name, updates, update_modified=False)
