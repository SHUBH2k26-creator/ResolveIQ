# admin only CRUD for technician profiles
from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
import bcrypt
import json
import secrets
from app import db
from app.models.technician import Technician
from app.models.user import User
from app.models.ticket import Ticket
from app.models.calendar_entry import CalendarEntry
from app.models.notification import Notification
from app.models.assignment_log import AssignmentLog

SKILL_CHOICES = ['Network', 'Hardware', 'Software', 'Email', 'Security', 'Other']

technicians_bp = Blueprint('technicians', __name__)

@technicians_bp.route('/technicians')
@login_required
def list_technicians():
    if current_user.role != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('dashboard.index'))

    techs = Technician.query.all()
    return render_template('technicians.html', technicians=techs)

@technicians_bp.route('/technicians/add', methods=['GET', 'POST'])
@login_required
def add_technician():
    if current_user.role != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        skills = request.form.getlist('skills')

        if not name or not email:
            flash('Name and email are required', 'error')
            return render_template('technician_form.html', tech=None)

        if User.query.filter_by(email=email).first():
            flash('That email is already in use', 'error')
            return render_template('technician_form.html', tech=None)

        # create user account with a one-time temporary password
        temp_password = secrets.token_urlsafe(9)
        pw = bcrypt.hashpw(temp_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        user = User(name=name, email=email, password_hash=pw, role='technician')
        db.session.add(user)
        db.session.commit()

        tech = Technician(
            user_id=user.id,
            name=name,
            email=email,
            skills=json.dumps(skills)
        )
        db.session.add(tech)
        db.session.commit()

        flash(f'Technician {name} added. Temporary password (shown once): {temp_password}', 'warning')
        return redirect(url_for('technicians.list_technicians'))

    return render_template('technician_form.html', tech=None)

@technicians_bp.route('/technicians/edit/<int:tech_id>', methods=['GET', 'POST'])
@login_required
def edit_technician(tech_id):
    if current_user.role != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('dashboard.index'))

    tech = Technician.query.get_or_404(tech_id)

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()

        if not name or not email:
            flash('Name and email are required', 'error')
            return render_template('technician_form.html', tech=tech)

        other = User.query.filter_by(email=email).first()
        if other and other.id != tech.user_id:
            flash('That email is already in use', 'error')
            return render_template('technician_form.html', tech=tech)

        # keep skills the form has no checkbox for
        extra = [s for s in tech.get_skills() if s not in SKILL_CHOICES]
        tech.name = name
        tech.email = email
        tech.skills = json.dumps(request.form.getlist('skills') + extra)

        # update the linked user too
        user = User.query.get(tech.user_id)
        if user:
            user.name = tech.name
            user.email = tech.email

        db.session.commit()
        flash(f'Technician {tech.name} updated', 'success')
        return redirect(url_for('technicians.list_technicians'))

    return render_template('technician_form.html', tech=tech)

@technicians_bp.route('/technicians/delete/<int:tech_id>', methods=['POST'])
@login_required
def delete_technician(tech_id):
    if current_user.role != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('dashboard.index'))

    tech = Technician.query.get_or_404(tech_id)

    name = tech.name

    # unassign their tickets and remove records that point at this technician
    Ticket.query.filter(Ticket.assigned_tech_id == tech.id, Ticket.status != 'Resolved').update({'status': 'Pending'})
    Ticket.query.filter_by(assigned_tech_id=tech.id).update({'assigned_tech_id': None})
    Notification.query.filter_by(technician_id=tech.id).delete()
    CalendarEntry.query.filter_by(technician_id=tech.id).delete()
    AssignmentLog.query.filter(
        (AssignmentLog.old_tech_id == tech.id) | (AssignmentLog.new_tech_id == tech.id)
    ).delete()

    # close the login but keep the user row, because old notes refer to it
    user = User.query.get(tech.user_id)
    if user and user.role == 'technician':
        user.email = f'removed-{user.id}@invalid'
        user.password_hash = bcrypt.hashpw(secrets.token_bytes(32), bcrypt.gensalt()).decode('utf-8')

    db.session.delete(tech)
    db.session.commit()

    flash(f'Technician {name} deleted', 'success')
    return redirect(url_for('technicians.list_technicians'))
