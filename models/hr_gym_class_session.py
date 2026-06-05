"""Gym class session model."""

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HrGymClassSession(models.Model):
    """Store the timetable entry for a gym class."""

    _name = 'hr.gym.class.session'
    _description = 'Gym Class Session'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'start_datetime desc, id desc'

    name = fields.Char(
        required=True, default=lambda self: self.env['ir.sequence'].next_by_code('hr.gym.class.session') or 'New'
    )
    class_type_id = fields.Many2one('hr.gym.class.type', required=True, string='Class Type')
    hall_id = fields.Many2one('hr.gym.hall', required=True, string='Hall')
    trainer_id = fields.Many2one('hr.gym.trainer', required=True, string='Trainer')
    start_datetime = fields.Datetime(required=True)
    end_datetime = fields.Datetime(required=True)
    duration_hours = fields.Float(
        string='Duration (Hours)', compute='_compute_duration_hours', store=True, readonly=False, aggregator='sum'
    )
    max_participants = fields.Integer(string='Max Participants', default=0)
    status = fields.Selection(
        [('planned', 'Planned'), ('done', 'Done'), ('cancelled', 'Cancelled')],
        default='planned',
        tracking=True,
    )
    client_id = fields.Many2one('hr.gym.client', string='Client', help='Used for individual sessions')
    booking_ids = fields.One2many('hr.gym.booking', 'session_id', string='Bookings')
    client_count = fields.Integer(compute='_compute_client_count', store=True, aggregator='sum')
    client_ids = fields.Many2many('hr.gym.client', compute='_compute_client_ids', string='Clients')
    counted_in_salary = fields.Boolean(default=True)
    hall_price_factor = fields.Float(related='hall_id.price_factor', readonly=True)
    trainer_price_factor = fields.Float(related='trainer_id.price_factor', readonly=True)
    base_price = fields.Float(string='Base Price', compute='_compute_base_price', store=True, aggregator='sum')
    final_price = fields.Float(string='Final Price', compute='_compute_final_price', store=True, aggregator='sum')
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id.id)
    note = fields.Text()

    @api.depends('start_datetime', 'end_datetime')
    def _compute_duration_hours(self):
        """Compute the session length in hours."""
        for session in self:
            if session.start_datetime and session.end_datetime:
                delta = session.end_datetime - session.start_datetime
                session.duration_hours = delta.total_seconds() / 3600.0
            else:
                session.duration_hours = 0.0

    @api.depends('class_type_id', 'hall_id', 'trainer_id')
    def _compute_base_price(self):
        """Compute the base class price from hall and trainer factors."""
        for session in self:
            base = session.class_type_id.base_price if session.class_type_id else 0.0
            if session.hall_id:
                base *= session.hall_id.price_factor or 1.0
            if session.trainer_id:
                base *= session.trainer_id.price_factor or 1.0
            session.base_price = base

    @api.depends('base_price')
    def _compute_final_price(self):
        """Keep the current implementation's final price equal to the base price."""
        for session in self:
            session.final_price = session.base_price

    @api.depends('booking_ids.state')
    def _compute_client_count(self):
        """Count all active bookings linked to the session."""
        for session in self:
            session.client_count = len(session.booking_ids.filtered(lambda b: b.state != 'cancelled'))

    @api.depends('booking_ids.client_id')
    def _compute_client_ids(self):
        """Collect booked clients for the session."""
        for session in self:
            session.client_ids = session.booking_ids.filtered(lambda b: b.state != 'cancelled').mapped('client_id')

    @api.constrains('start_datetime', 'end_datetime', 'trainer_id', 'hall_id', 'status')
    def _check_schedule_conflicts(self):
        """Reject overlapping hall or trainer assignments."""
        for session in self.filtered(lambda s: s.status != 'cancelled'):
            if session.start_datetime >= session.end_datetime:
                raise ValidationError('Session end time must be later than start time.')
            overlaps = self.search(
                [
                    ('id', '!=', session.id),
                    ('status', '!=', 'cancelled'),
                    ('trainer_id', '=', session.trainer_id.id),
                    ('start_datetime', '<', session.end_datetime),
                    ('end_datetime', '>', session.start_datetime),
                ],
                limit=1,
            )
            if overlaps:
                raise ValidationError('The trainer is already assigned to another session at this time.')
            hall_overlap = self.search(
                [
                    ('id', '!=', session.id),
                    ('status', '!=', 'cancelled'),
                    ('hall_id', '=', session.hall_id.id),
                    ('start_datetime', '<', session.end_datetime),
                    ('end_datetime', '>', session.start_datetime),
                ],
                limit=1,
            )
            if hall_overlap:
                raise ValidationError('The hall is already occupied at this time.')

    @api.model_create_multi
    def create(self, vals_list):
        """Assign a sequence number after creation if needed."""
        records = super().create(vals_list)
        for record in records:
            if not record.name or record.name == 'New':
                record.name = self.env['ir.sequence'].next_by_code('hr.gym.class.session') or 'New'
        return records

    def action_set_done(self):
        """Mark the session as done and create a booking for individual sessions."""
        for session in self:
            session.status = 'done'
            if session.class_type_id.mode == 'individual' and session.client_id and not session.booking_ids:
                self.env['hr.gym.booking'].create(
                    {
                        'session_id': session.id,
                        'client_id': session.client_id.id,
                        'state': 'attended',
                    }
                )

    def action_cancel(self):
        """Cancel the session."""
        self.write({'status': 'cancelled'})

    def action_open_booking_wizard(self):
        """Open the booking wizard for the session."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Book Client',
            'res_model': 'hr.gym.booking.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_session_id': self.id},
        }

    def _schedule_interval(self):
        """Return the session interval for reuse in schedule checks."""
        self.ensure_one()
        return self.start_datetime, self.end_datetime
