"""Transient wizard for salary calculation."""

from odoo import fields, models


class HrGymSalaryWizard(models.TransientModel):
    """Collect trainer and period parameters for salary generation."""

    _name = 'hr.gym.salary.wizard'
    _description = 'Gym Salary Wizard'

    trainer_id = fields.Many2one('hr.gym.trainer', required=True)
    period_date = fields.Date(required=True, default=fields.Date.context_today)

    def action_open_salary(self):
        """Open or create the salary record for the selected month."""
        self.ensure_one()
        salary = self.env['hr.gym.trainer.salary'].search(
            [
                ('trainer_id', '=', self.trainer_id.id),
                ('year', '=', self.period_date.year),
                ('month', '=', str(self.period_date.month)),
            ],
            limit=1,
        )
        if not salary:
            salary = self.env['hr.gym.trainer.salary'].create(
                {
                    'trainer_id': self.trainer_id.id,
                    'year': self.period_date.year,
                    'month': str(self.period_date.month),
                }
            )
        salary.action_compute_lines()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Trainer Salary',
            'res_model': 'hr.gym.trainer.salary',
            'view_mode': 'form',
            'res_id': salary.id,
            'target': 'current',
        }
