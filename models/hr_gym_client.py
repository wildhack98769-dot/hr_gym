"""Gym client model."""

from odoo import api, fields, models


class HrGymClient(models.Model):
    """Keep client contacts and booking/payment history."""

    _name = 'hr.gym.client'
    _description = 'Gym Client'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(required=True, tracking=True, translate=True)
    image_1920 = fields.Image(string='Image')
    phone = fields.Char(tracking=True)
    email = fields.Char(tracking=True)
    birth_date = fields.Date()
    discount_card_id = fields.Many2one('hr.gym.discount.card', string='Discount Card')
    active = fields.Boolean(default=True)
    booking_ids = fields.One2many('hr.gym.booking', 'client_id', string='Bookings')
    payment_ids = fields.One2many('hr.gym.payment', 'client_id', string='Payments')
    session_ids = fields.Many2many('hr.gym.class.session', compute='_compute_session_ids', string='Sessions')
    current_booking_count = fields.Integer(compute='_compute_current_booking_count')

    @api.depends('booking_ids.session_id')
    def _compute_session_ids(self):
        """Mirror sessions reached through bookings."""
        for client in self:
            client.session_ids = client.booking_ids.mapped('session_id')

    @api.depends('booking_ids.state')
    def _compute_current_booking_count(self):
        """Count all bookings that are not cancelled."""
        for client in self:
            client.current_booking_count = len(client.booking_ids.filtered(lambda b: b.state not in ('cancelled',)))
