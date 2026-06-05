"""QWeb report data providers for HR Gym."""

from odoo import api, models


class HrGymSessionReport(models.AbstractModel):
    """Provide the session PDF report context with sudoed records."""

    _name = 'report.hr_gym.report_hr_gym_session_document'
    _description = 'Gym Session PDF Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        """Return report values for gym sessions."""
        docs = self.env['hr.gym.class.session'].sudo().with_context(active_test=False).browse(docids)
        return {
            'doc_ids': docids,
            'doc_model': 'hr.gym.class.session',
            'docs': docs,
            'data': data,
        }


class HrGymClientHistoryReport(models.AbstractModel):
    """Provide the client history PDF report context with sudoed records."""

    _name = 'report.hr_gym.report_hr_gym_client_history_document'
    _description = 'Gym Client History PDF Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        """Return report values for client history."""
        docs = self.env['hr.gym.client'].sudo().with_context(active_test=False).browse(docids)
        return {
            'doc_ids': docids,
            'doc_model': 'hr.gym.client',
            'docs': docs,
            'data': data,
        }


class HrGymTrainerHistoryReport(models.AbstractModel):
    """Provide the trainer history PDF report context with sudoed records."""

    _name = 'report.hr_gym.report_hr_gym_trainer_history_document'
    _description = 'Gym Trainer History PDF Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        """Return report values for trainer history."""
        docs = self.env['hr.gym.trainer'].sudo().with_context(active_test=False).browse(docids)
        return {
            'doc_ids': docids,
            'doc_model': 'hr.gym.trainer',
            'docs': docs,
            'data': data,
        }


class HrGymSalaryReport(models.AbstractModel):
    """Provide the salary PDF report context with sudoed records."""

    _name = 'report.hr_gym.report_hr_gym_salary_document'
    _description = 'Gym Trainer Salary PDF Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        """Return report values for salary slips."""
        docs = self.env['hr.gym.trainer.salary'].sudo().with_context(active_test=False).browse(docids)
        return {
            'doc_ids': docids,
            'doc_model': 'hr.gym.trainer.salary',
            'docs': docs,
            'data': data,
        }
