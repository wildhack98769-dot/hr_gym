Gym Management
==============

Overview
--------

``hr_gym`` is an Odoo module for managing a gym business: halls, class types,
discount cards, clients, trainers, schedules, bookings, payments, salary
calculations, reports, and printouts.

Implemented areas
------------------

* Hall management with schedules and utilization reports.
* Discount cards with discount calculation for bookings.
* Clients and trainers with linked histories.
* Class sessions with conflict checks for hall and trainer scheduling.
* Bookings and payment tracking.
* Trainer salary calculation by worked hours.
* PDF reports for sessions, client history, trainer history, and salaries.
* Wizard flows for booking and salary calculation.

Security
--------

The module defines a security category and two user groups:

* ``Gym User``
* ``Gym Admin``

The admin group inherits the user group.

Tests
-----

The test suite covers booking pricing, schedule conflicts, payments, salary
calculation, report registration, and model-level behavior.
