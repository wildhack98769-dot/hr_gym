"""Gym trainer model."""

from odoo import api, fields, models


class HrGymTrainer(models.Model):
    """Keep trainer profile, workload, and salary linkage."""

    _name = 'hr.gym.trainer'
    _description = 'Gym Trainer'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(required=True, tracking=True, translate=True)
    image_1920 = fields.Image(string='Image')
    phone = fields.Char(tracking=True)
    email = fields.Char(tracking=True)
    specialization = fields.Char()
    hourly_rate = fields.Float(string='Hourly Rate', required=True, default=0.0)
    price_factor = fields.Float(string='Price Factor', default=1.0)
    active = fields.Boolean(default=True)
    hall_ids = fields.Many2many('hr.gym.hall', string='Allowed Halls')
    session_ids = fields.One2many('hr.gym.class.session', 'trainer_id', string='Sessions')
    salary_ids = fields.One2many('hr.gym.trainer.salary', 'trainer_id', string='Salary Records')
    current_month_hours = fields.Float(compute='_compute_workload')
    current_month_salary = fields.Float(compute='_compute_workload')

    @api.depends('session_ids.status', 'session_ids.start_datetime', 'session_ids.duration_hours', 'hourly_rate')
    def _compute_workload(self):
        """Compute current month hours and salary from done sessions."""
        today = fields.Date.context_today(self)
        first_day = today.replace(day=1)
        for trainer in self:
            sessions = trainer.session_ids.filtered(
                lambda s: s.status == 'done' and s.start_datetime and s.start_datetime.date() >= first_day
            )
            trainer.current_month_hours = sum(s.duration_hours for s in sessions)
            trainer.current_month_salary = trainer.current_month_hours * trainer.hourly_rate

    def get_work_sessions(self, date_from, date_to):
        """Return done sessions that fall into the requested period."""
        self.ensure_one()
        return self.session_ids.filtered(
            lambda s: (
                s.status == 'done'
                and s.start_datetime
                and date_from <= s.start_datetime.date() <= date_to
                and s.counted_in_salary
            )
        )

    def action_open_salary_wizard(self):
        """Open the salary calculation wizard for this trainer."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Trainer Salary',
            'res_model': 'hr.gym.salary.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_trainer_id': self.id,
                'default_period_date': fields.Date.context_today(self),
            },
        }
