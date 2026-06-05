"""Gym hall model."""

from odoo import api, fields, models


class HrGymHall(models.Model):
    """Store hall metadata, capacity, and schedule counters."""

    _name = 'hr.gym.hall'
    _description = 'Gym Hall'
    _order = 'parent_path, name'
    _parent_name = 'parent_id'
    _parent_store = True

    name = fields.Char(required=True, translate=True)
    parent_id = fields.Many2one('hr.gym.hall', string='Parent Hall', ondelete='cascade')
    parent_path = fields.Char(index=True)
    image_1920 = fields.Image(string='Image')
    description = fields.Text()
    capacity = fields.Integer(required=True, default=1)
    class_type_ids = fields.Many2many('hr.gym.class.type', string='Available Class Types')
    active = fields.Boolean(default=True)
    schedule_note = fields.Text(string='Usage Schedule')
    price_factor = fields.Float(string='Price Factor', default=1.0)
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id.id)
    session_ids = fields.One2many('hr.gym.class.session', 'hall_id', string='Sessions')
    total_capacity = fields.Integer(compute='_compute_total_capacity')
    booking_count = fields.Integer(compute='_compute_booking_count')
    session_count = fields.Integer(compute='_compute_session_count')

    def _get_descendant_halls(self):
        """Return this hall and all child halls in the hierarchy."""
        self.ensure_one()
        return self.search([('id', 'child_of', self.id)])

    @api.depends('capacity', 'parent_id')
    def _compute_total_capacity(self):
        """Sum capacity across the hall subtree."""
        for hall in self:
            descendant_halls = hall._get_descendant_halls()
            hall.total_capacity = sum(descendant_halls.mapped('capacity'))

    @api.depends('session_ids.booking_ids')
    def _compute_booking_count(self):
        """Count bookings for this hall and all its descendants."""
        for hall in self:
            descendant_halls = hall._get_descendant_halls()
            sessions = self.env['hr.gym.class.session'].search([('hall_id', 'in', descendant_halls.ids)])
            hall.booking_count = sum(len(session.booking_ids) for session in sessions)

    @api.depends('session_ids')
    def _compute_session_count(self):
        """Count sessions for this hall and all its descendants."""
        for hall in self:
            descendant_halls = hall._get_descendant_halls()
            hall.session_count = self.env['hr.gym.class.session'].search_count(
                [('hall_id', 'in', descendant_halls.ids)]
            )

    def action_open_schedule(self):
        """Open the schedule view filtered by this hall."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Session Schedule',
            'res_model': 'hr.gym.class.session',
            'view_mode': 'calendar,list,form',
            'target': 'current',
            'domain': [('hall_id', 'child_of', self.id)],
        }
