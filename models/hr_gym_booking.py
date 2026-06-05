"""Gym booking model."""

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HrGymBooking(models.Model):
    """Store client bookings for gym sessions."""

    _name = 'hr.gym.booking'
    _description = 'Gym Booking'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(
        default=lambda self: self.env['ir.sequence'].next_by_code('hr.gym.booking') or 'New', readonly=True
    )
    session_id = fields.Many2one('hr.gym.class.session', required=True, string='Session', ondelete='cascade')
    client_id = fields.Many2one('hr.gym.client', required=True, string='Client')
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id.id)
    price_before_discount = fields.Float(string='Base Price', readonly=True)
    discount_rate = fields.Float(string='Discount %', readonly=True)
    discount_amount = fields.Float(string='Discount Amount', readonly=True)
    final_price = fields.Float(string='Final Price', readonly=True)
    state = fields.Selection(
        [('draft', 'Draft'), ('confirmed', 'Confirmed'), ('attended', 'Attended'), ('cancelled', 'Cancelled')],
        default='draft',
        tracking=True,
    )
    payment_ids = fields.One2many('hr.gym.payment', 'booking_id', string='Payments')
    paid_amount = fields.Float(compute='_compute_paid_amount', store=True, aggregator='sum')
    balance = fields.Float(compute='_compute_balance', store=True, aggregator='sum')
    hall_id = fields.Many2one(related='session_id.hall_id', store=True, readonly=True)
    class_type_id = fields.Many2one(related='session_id.class_type_id', store=True, readonly=True)
    trainer_id = fields.Many2one(related='session_id.trainer_id', store=True, readonly=True)
    session_start = fields.Datetime(related='session_id.start_datetime', store=True, readonly=True)
    session_end = fields.Datetime(related='session_id.end_datetime', store=True, readonly=True)

    @api.depends('payment_ids.amount', 'payment_ids.state')
    def _compute_paid_amount(self):
        """Sum all posted payments for the booking."""
        for booking in self:
            booking.paid_amount = sum(payment.amount for payment in booking.payment_ids if payment.state == 'posted')

    @api.depends('final_price', 'paid_amount')
    def _compute_balance(self):
        """Compute the remaining amount due."""
        for booking in self:
            booking.balance = max(booking.final_price - booking.paid_amount, 0.0)

    @api.model_create_multi
    def create(self, vals_list):
        """Calculate pricing and enforce capacity rules before saving."""
        records = self.browse()
        for vals in vals_list:
            session = self.env['hr.gym.class.session'].browse(vals['session_id'])
            client = self.env['hr.gym.client'].browse(vals['client_id'])
            if session.status == 'cancelled':
                raise ValidationError('Cannot book a cancelled session.')
            if session.class_type_id.mode == 'individual':
                existing = self.search([('session_id', '=', session.id), ('state', '!=', 'cancelled')], limit=1)
                if existing:
                    raise ValidationError('An individual session can be booked by only one client.')
            else:
                active_count = self.search_count(
                    [
                        ('session_id', '=', session.id),
                        ('state', '!=', 'cancelled'),
                    ]
                )
                limit = session.max_participants or session.hall_id.capacity
                if active_count >= limit:
                    raise ValidationError('The session has reached its participant capacity.')

            discount_card = client.discount_card_id
            discount_rate = 0.0
            if discount_card and discount_card.active:
                if not discount_card.valid_from or discount_card.valid_from <= fields.Date.context_today(self):
                    if not discount_card.valid_to or discount_card.valid_to >= fields.Date.context_today(self):
                        if not discount_card.class_type_ids or session.class_type_id in discount_card.class_type_ids:
                            discount_rate = discount_card.discount_percent

            base_price = session.final_price or session.base_price
            discount_amount = base_price * discount_rate / 100.0
            vals.update(
                {
                    'price_before_discount': base_price,
                    'discount_rate': discount_rate,
                    'discount_amount': discount_amount,
                    'final_price': base_price - discount_amount,
                }
            )
            records |= super().create([vals])
        return records

    def action_confirm(self):
        """Confirm a booking."""
        for booking in self:
            if booking.session_id.status == 'cancelled':
                raise ValidationError('Cannot confirm a booking for a cancelled session.')
            booking.state = 'confirmed'

    def action_mark_attended(self):
        """Mark a booking attended and sync the parent session state."""
        for booking in self:
            booking.state = 'attended'
            if booking.session_id.status != 'done':
                booking.session_id.status = 'done'

    def action_cancel(self):
        """Cancel the booking."""
        self.write({'state': 'cancelled'})

    @api.constrains('session_id', 'client_id', 'state')
    def _check_duplicate_booking(self):
        """Prevent duplicate active bookings for the same client and session."""
        for booking in self.filtered(lambda b: b.state != 'cancelled'):
            duplicate = self.search(
                [
                    ('id', '!=', booking.id),
                    ('session_id', '=', booking.session_id.id),
                    ('client_id', '=', booking.client_id.id),
                    ('state', '!=', 'cancelled'),
                ],
                limit=1,
            )
            if duplicate:
                raise ValidationError('The client is already booked for this session.')
