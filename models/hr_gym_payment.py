"""Gym payment model."""

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HrGymPayment(models.Model):
    """Track payments and their accounting journal entries."""

    _name = 'hr.gym.payment'
    _description = 'Gym Payment'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'payment_date desc, id desc'

    name = fields.Char(
        default=lambda self: self.env['ir.sequence'].next_by_code('hr.gym.payment') or 'New', readonly=True
    )
    client_id = fields.Many2one('hr.gym.client', required=True, string='Client')
    booking_id = fields.Many2one('hr.gym.booking', string='Booking', ondelete='set null')
    journal_id = fields.Many2one(
        'account.journal',
        string='Journal',
        required=True,
        domain="[('type', 'in', ('cash', 'bank', 'general'))]",
        default=lambda self: self._default_journal_id(),
    )
    session_id = fields.Many2one(related='booking_id.session_id', store=True, readonly=True)
    hall_id = fields.Many2one(related='session_id.hall_id', store=True, readonly=True)
    class_type_id = fields.Many2one(related='session_id.class_type_id', store=True, readonly=True)
    trainer_id = fields.Many2one(related='session_id.trainer_id', store=True, readonly=True)
    payment_date = fields.Date(default=fields.Date.context_today, required=True)
    amount = fields.Float(required=True, default=0.0, aggregator='sum')
    method = fields.Selection(
        [('cash', 'Cash'), ('card', 'Card'), ('transfer', 'Transfer'), ('other', 'Other')],
        default='cash',
        required=True,
    )
    state = fields.Selection(
        [('draft', 'Draft'), ('posted', 'Posted'), ('cancelled', 'Cancelled')], default='draft', required=True
    )
    note = fields.Char()
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id.id)
    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True, copy=False)
    move_state = fields.Selection(related='move_id.state', string='Entry State', readonly=True)

    @api.model
    def _default_journal_id(self):
        """Pick a suitable journal for the current payment method."""
        journal_type = 'cash'
        if self.env.context.get('default_method') in ('card', 'transfer'):
            journal_type = 'bank'
        elif self.env.context.get('default_method') == 'other':
            journal_type = 'general'
        journal = self.env['account.journal'].search(
            [('type', '=', journal_type), ('company_id', '=', self.env.company.id)],
            limit=1,
        )
        if not journal:
            journal = self.env['account.journal'].search(
                [('type', 'in', ('cash', 'bank', 'general')), ('company_id', '=', self.env.company.id)],
                limit=1,
            )
        return journal.id

    @api.onchange('method')
    def _onchange_method(self):
        """Update the journal when the payment method changes."""
        for payment in self:
            journal_type = 'cash'
            if payment.method in ('card', 'transfer'):
                journal_type = 'bank'
            elif payment.method == 'other':
                journal_type = 'general'
            payment.journal_id = (
                self.env['account.journal'].search(
                    [('type', '=', journal_type), ('company_id', '=', self.env.company.id)],
                    limit=1,
                )
                or payment.journal_id
            )

    def _get_income_account(self):
        """Find an income account for the accounting move."""
        account = self.env['account.account'].search(
            [('account_type', 'in', ('income', 'income_other'))],
            limit=1,
        )
        if not account:
            raise ValidationError('Please configure at least one income account for the company.')
        return account

    def _ensure_account_move(self):
        """Create and post the accounting move that mirrors the payment."""
        self.ensure_one()
        if self.move_id:
            return self.move_id
        if not self.journal_id:
            raise ValidationError('Please select a journal for the payment.')
        if not self.journal_id.default_account_id:
            raise ValidationError('The selected journal does not have a default account configured.')
        if self.amount <= 0:
            raise ValidationError('Payment amount must be greater than zero.')

        income_account = self._get_income_account()
        move_vals = {
            'move_type': 'entry',
            'date': self.payment_date,
            'journal_id': self.journal_id.id,
            'ref': self.name,
            'line_ids': [
                (
                    0,
                    0,
                    {
                        'name': self.name,
                        'account_id': self.journal_id.default_account_id.id,
                        'debit': self.amount,
                        'credit': 0.0,
                    },
                ),
                (
                    0,
                    0,
                    {
                        'name': self.name,
                        'account_id': income_account.id,
                        'debit': 0.0,
                        'credit': self.amount,
                    },
                ),
            ],
        }
        move = self.env['account.move'].create(move_vals)
        move.action_post()
        self.move_id = move.id
        return move

    @api.model_create_multi
    def create(self, vals_list):
        """Create the payment and auto-post accounting if requested."""
        records = super().create(vals_list)
        for payment in records:
            if payment.state == 'posted':
                payment._ensure_account_move()
        return records

    def action_post(self):
        """Post the payment and its journal entry."""
        for payment in self:
            payment._ensure_account_move()
            payment.state = 'posted'
        return True

    def action_cancel(self):
        """Cancel the payment unless the journal entry is already posted."""
        for payment in self:
            if payment.move_id and payment.move_id.state == 'posted':
                raise ValidationError('Posted accounting entries cannot be cancelled from the gym module.')
            payment.state = 'cancelled'
        return True
