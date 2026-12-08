# Copyright (c) 2023, 8848 Digital LLP and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import format_date, format_time, get_link_to_form, getdate
from gke_customization.gke_hrms.doctype.monthly_in_out_log.monthly_in_out_log import (
	refresh_monthly_in_out_logs,
)

class PersonalOutLog(Document):

	def validate(self):
		self.validate_duplicate_entry()

	def validate_duplicate_entry(self):
		if self.is_cancelled or not (self.employee and self.date and self.out_time):
			return

		existing_log = frappe.db.get_value(
			"Personal Out Log",
			{
				"employee": self.employee,
				"date": self.date,
				"out_time": self.out_time,
				"is_cancelled": 0,
				"name": ["!=", self.name],
			},
			"name",
		)
		if existing_log:
			frappe.throw(
				_("Personal Out Log {0} already exists for Employee {1} on {2} with Out Time {3}").format(
					get_link_to_form("Personal Out Log", existing_log),
					frappe.bold(self.employee),
					frappe.bold(format_date(self.date)),
					frappe.bold(format_time(self.out_time)),
				),
				title=_("Duplicate Entry"),
			)

	def after_insert(self):
		self.update_monthly_in_out_log()

	def update_monthly_in_out_log(self):
		"""Refresh the Monthly In-Out Log of the day's attendance when Personal Out Log changes."""
		if not self.employee or not self.date:
			return

		attendance_name = frappe.db.get_value(
			"Attendance",
			{
				"employee": self.employee,
				"company": self.company,
				"attendance_date": getdate(self.date),
				"docstatus": ["<", 2],
			},
			"name",
		)
		if not attendance_name:
			return

		try:
			refresh_monthly_in_out_logs([attendance_name])
		except Exception:
			frappe.log_error(
				title="Monthly In-Out Log Update Error - Personal Out Log",
				message=frappe.get_traceback(),
			)

	def after_delete(self):
		self.update_monthly_in_out_log()