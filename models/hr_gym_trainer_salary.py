"""Gym trainer salary models."""

from datetime import date, datetime, time

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HrGymTrainerSalary(models.Model):
    """Store a salary period and the computed payout for one trainer."""

    _name = 'hr.gym.trainer.salary'
    _description = 'Gym Trainer Salary'
    _order = 'year desc, month desc, id desc'

    name = fields.Char(
        default=lambda self: self.env['ir.sequence'].next_by_code('hr.gym.trainer.salary') or 'New', readonly=True
    )
    trainer_id = fields.Many2one('hr.gym.trainer', required=True, string='Trainer')
    year = fields.Integer(required=True, default=lambda self: fields.Date.context_today(self).year)
    month = fields.Selection(
        [(str(i), f'{i:02d}') for i in range(1, 13)],
        required=True,
        default=lambda self: str(fields.Date.context_today(self).month),
    )
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id.id)
    line_ids = fields.One2many('hr.gym.trainer.salary.line', 'salary_id', string='Sessions')
    work_hours = fields.Float(compute='_compute_totals', store=True, aggregator='sum')
    hourly_rate = fields.Float(related='trainer_id.hourly_rate', readonly=True, store=True)
    amount = fields.Float(compute='_compute_totals', store=True, aggregator='sum')
    state = fields.Selection([('draft', 'Draft'), ('paid', 'Paid')], default='draft', tracking=True)
    paid_date = fields.Date()

    def _period_bounds(self):
        """Return the inclusive start and exclusive end boundaries for the salary month."""
        self.ensure_one()
        first = date(self.year, int(self.month), 1)
        if self.month == '12':
            next_month = date(self.year + 1, 1, 1)
        else:
            next_month = date(self.year, int(self.month) + 1, 1)
        return first, next_month

    def _period_datetimes(self):
        """Return datetime bounds for searching sessions in the salary month."""
        self.ensure_one()
        first, next_month = self._period_bounds()
        return datetime.combine(first, time.min), datetime.combine(next_month, time.min)

    def get_work_sessions(self, date_from, date_to):
        """Return done sessions that fall into the requested period."""
        self.ensure_one()
        start_dt = datetime.combine(date_from, time.min)
        end_dt = datetime.combine(date_to, time.max)
        return self.env['hr.gym.class.session'].search(
            [
                ('trainer_id', '=', self.trainer_id.id),
                ('status', '=', 'done'),
                ('counted_in_salary', '=', True),
                ('start_datetime', '>=', start_dt),
                ('start_datetime', '<=', end_dt),
            ],
            order='start_datetime, id',
        )

    @api.depends('line_ids.duration_hours', 'trainer_id.hourly_rate')
    def _compute_totals(self):
        """Aggregate counted hours and compute the salary amount."""
        for salary in self:
            salary.work_hours = sum(line.duration_hours for line in salary.line_ids if line.counted_in_salary)
            salary.amount = salary.work_hours * salary.hourly_rate

    def action_compute_lines(self):
        """Rebuild salary lines from the trainer's worked sessions."""
        for salary in self:
            start_dt, end_dt = salary._period_datetimes()
            sessions = self.env['hr.gym.class.session'].search(
                [
                    ('trainer_id', '=', salary.trainer_id.id),
                    ('status', '=', 'done'),
                    ('counted_in_salary', '=', True),
                    ('start_datetime', '>=', start_dt),
                    ('start_datetime', '<', end_dt),
                ],
                order='start_datetime, id',
            )
            salary.line_ids = [
                (5, 0, 0),
                *[
                    (
                        0,
                        0,
                        {
                            'session_id': session.id,
                            'date': session.start_datetime.date(),
                            'start_time': session.start_datetime,
                            'end_time': session.end_datetime,
                            'duration_hours': session.duration_hours,
                            'hall_id': session.hall_id.id,
                            'class_type_id': session.class_type_id.id,
                            'client_count': session.client_count,
                            'client_ids': [(6, 0, session.client_ids.ids)],
                            'session_status': session.status,
                            'counted_in_salary': session.counted_in_salary,
                        },
                    )
                    for session in sessions
                ],
            ]

    def action_mark_paid(self):
        """Mark the salary as paid and store the payment date."""
        self.write({'state': 'paid', 'paid_date': fields.Date.context_today(self)})

    @api.model_create_multi
    def create(self, vals_list):
        """Assign a sequence name after the salary is created."""
        records = super().create(vals_list)
        for salary in records:
            if not salary.name or salary.name == 'New':
                salary.name = self.env['ir.sequence'].next_by_code('hr.gym.trainer.salary') or 'New'
        return records


class HrGymTrainerSalaryLine(models.Model):
    """Store one line of salary computation for a trainer session."""

    _name = 'hr.gym.trainer.salary.line'
    _description = 'Gym Trainer Salary Line'
    _order = 'date, id'

    salary_id = fields.Many2one('hr.gym.trainer.salary', required=True, ondelete='cascade')
    session_id = fields.Many2one('hr.gym.class.session', required=True, ondelete='cascade')
    date = fields.Date(required=True)
    start_time = fields.Datetime(required=True)
    end_time = fields.Datetime(required=True)
    duration_hours = fields.Float(required=True)
    hall_id = fields.Many2one('hr.gym.hall', required=True)
    class_type_id = fields.Many2one('hr.gym.class.type', required=True)
    client_count = fields.Integer(default=0)
    client_ids = fields.Many2many('hr.gym.client', string='Clients')
    session_status = fields.Selection(
        [('planned', 'Planned'), ('done', 'Done'), ('cancelled', 'Cancelled')], required=True
    )
    counted_in_salary = fields.Boolean(default=True)

    @api.constrains('session_id')
    def _check_unique_session(self):
        """Prevent the same session from being counted twice."""
        for line in self:
            duplicate = self.search([('id', '!=', line.id), ('session_id', '=', line.session_id.id)], limit=1)
            if duplicate:
                raise ValidationError('A session can be counted only once in salary calculation.')
