from __future__ import annotations

import os
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from db import close_db, execute_db, init_db, query_db


BASE_DIR = Path(__file__).resolve().parent


def create_app() -> Flask:
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-me')
    app.config['DATABASE'] = str(BASE_DIR / 'instance' / 'barbearia.db')

    app.teardown_appcontext(close_db)

    # Cria o banco automaticamente se ele ainda não existir.
    if not Path(app.config['DATABASE']).exists():
        init_db(app)

    register_routes(app)
    return app





def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if 'user_id' not in session:
            flash('Faça login para continuar.', 'warning')
            return redirect(url_for('login'))
        return view(*args, **kwargs)
    return wrapped


def register_routes(app: Flask) -> None:
    @app.context_processor
    def inject_user():
        return {'current_user': session.get('user_name')}

    @app.route('/')
    def index():
        return redirect(url_for('dashboard') if 'user_id' in session else url_for('login'))

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            email = request.form.get('email', '').strip().lower()
            password = request.form.get('password', '')

            user = query_db('SELECT * FROM users WHERE email = ?', (email,), one=True)
            if user and check_password_hash(user['password_hash'], password):
                session.clear()
                session['user_id'] = user['id']
                session['user_name'] = user['name']
                session['user_role'] = user['role']
                flash('Bem-vindo ao sistema da Barbearia PI', 'success')
                return redirect(url_for('dashboard'))

            flash('E-mail ou senha inválidos.', 'danger')

        return render_template('login.html')

    @app.route('/logout')
    def logout():
        session.clear()
        flash('Você saiu do sistema.', 'info')
        return redirect(url_for('login'))

    @app.route('/dashboard')
    @login_required
    def dashboard():
        stats = {
            'clients': query_db('SELECT COUNT(*) AS total FROM clients', one=True)['total'],
            'professionals': query_db('SELECT COUNT(*) AS total FROM professionals', one=True)['total'],
            'services': query_db('SELECT COUNT(*) AS total FROM services', one=True)['total'],
            'appointments': query_db('SELECT COUNT(*) AS total FROM appointments', one=True)['total'],
        }

        upcoming = query_db(
            '''
            SELECT a.id, a.start_at, a.end_at, a.status,
                   c.name AS client_name,
                   p.name AS professional_name,
                   s.name AS service_name
            FROM appointments a
            JOIN clients c ON c.id = a.client_id
            JOIN professionals p ON p.id = a.professional_id
            JOIN services s ON s.id = a.service_id
            ORDER BY a.start_at ASC
            LIMIT 5
            '''
        )
        return render_template('dashboard.html', stats=stats, upcoming=upcoming)

    # Clients
    @app.route('/clients')
    @login_required
    def clients_list():
        clients = query_db('SELECT * FROM clients ORDER BY name ASC')
        return render_template('clients.html', clients=clients)

    @app.route('/clients/new', methods=['GET', 'POST'])
    @login_required
    def clients_new():
        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            phone = request.form.get('phone', '').strip()
            email = request.form.get('email', '').strip() or None
            if not name or not phone:
                flash('Nome e telefone são obrigatórios.', 'danger')
            else:
                execute_db('INSERT INTO clients (name, phone, email) VALUES (?, ?, ?)', (name, phone, email))
                flash('Cliente cadastrado com sucesso.', 'success')
                return redirect(url_for('clients_list'))
        return render_template('client_form.html', client=None)

    @app.route('/clients/<int:client_id>/edit', methods=['GET', 'POST'])
    @login_required
    def clients_edit(client_id: int):
        client = query_db('SELECT * FROM clients WHERE id = ?', (client_id,), one=True)
        if client is None:
            flash('Cliente não encontrado.', 'warning')
            return redirect(url_for('clients_list'))

        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            phone = request.form.get('phone', '').strip()
            email = request.form.get('email', '').strip() or None
            if not name or not phone:
                flash('Nome e telefone são obrigatórios.', 'danger')
            else:
                execute_db(
                    'UPDATE clients SET name = ?, phone = ?, email = ? WHERE id = ?',
                    (name, phone, email, client_id),
                )
                flash('Cliente atualizado com sucesso.', 'success')
                return redirect(url_for('clients_list'))

        return render_template('client_form.html', client=client)

    @app.route('/clients/<int:client_id>/delete', methods=['POST'])
    @login_required
    def clients_delete(client_id: int):
        try:
            execute_db('DELETE FROM clients WHERE id = ?', (client_id,))
            flash('Cliente removido.', 'success')
        except Exception:
            flash('Não foi possível excluir este cliente porque ele está ligado a um agendamento.', 'danger')
        return redirect(url_for('clients_list'))

    # Professionals
    @app.route('/professionals')
    @login_required
    def professionals_list():
        professionals = query_db('SELECT * FROM professionals ORDER BY name ASC')
        return render_template('professionals.html', professionals=professionals)

    @app.route('/professionals/new', methods=['GET', 'POST'])
    @login_required
    def professionals_new():
        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            phone = request.form.get('phone', '').strip() or None
            specialty = request.form.get('specialty', '').strip()
            status = request.form.get('status', 'Ativo').strip()
            if not name or not specialty:
                flash('Nome e especialidade são obrigatórios.', 'danger')
            else:
                execute_db(
                    'INSERT INTO professionals (name, phone, specialty, status) VALUES (?, ?, ?, ?)',
                    (name, phone, specialty, status),
                )
                flash('Profissional cadastrado com sucesso.', 'success')
                return redirect(url_for('professionals_list'))
        return render_template('professional_form.html', professional=None)

    @app.route('/professionals/<int:professional_id>/edit', methods=['GET', 'POST'])
    @login_required
    def professionals_edit(professional_id: int):
        professional = query_db('SELECT * FROM professionals WHERE id = ?', (professional_id,), one=True)
        if professional is None:
            flash('Profissional não encontrado.', 'warning')
            return redirect(url_for('professionals_list'))

        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            phone = request.form.get('phone', '').strip() or None
            specialty = request.form.get('specialty', '').strip()
            status = request.form.get('status', 'Ativo').strip()
            if not name or not specialty:
                flash('Nome e especialidade são obrigatórios.', 'danger')
            else:
                execute_db(
                    'UPDATE professionals SET name = ?, phone = ?, specialty = ?, status = ? WHERE id = ?',
                    (name, phone, specialty, status, professional_id),
                )
                flash('Profissional atualizado com sucesso.', 'success')
                return redirect(url_for('professionals_list'))

        return render_template('professional_form.html', professional=professional)

    @app.route('/professionals/<int:professional_id>/delete', methods=['POST'])
    @login_required
    def professionals_delete(professional_id: int):
        try:
            execute_db('DELETE FROM professionals WHERE id = ?', (professional_id,))
            flash('Profissional removido.', 'success')
        except Exception:
            flash('Não foi possível excluir este profissional porque ele está ligado a um agendamento.', 'danger')
        return redirect(url_for('professionals_list'))

    # Services
    @app.route('/services')
    @login_required
    def services_list():
        services = query_db('SELECT * FROM services ORDER BY name ASC')
        return render_template('services.html', services=services)

    @app.route('/services/new', methods=['GET', 'POST'])
    @login_required
    def services_new():
        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            duration_minutes = request.form.get('duration_minutes', '').strip()
            price = request.form.get('price', '').strip().replace(',', '.')
            if not name or not duration_minutes:
                flash('Nome e duração são obrigatórios.', 'danger')
            else:
                execute_db(
                    'INSERT INTO services (name, duration_minutes, price) VALUES (?, ?, ?)',
                    (name, int(duration_minutes), float(price or 0)),
                )
                flash('Serviço cadastrado com sucesso.', 'success')
                return redirect(url_for('services_list'))
        return render_template('service_form.html', service=None)

    @app.route('/services/<int:service_id>/edit', methods=['GET', 'POST'])
    @login_required
    def services_edit(service_id: int):
        service = query_db('SELECT * FROM services WHERE id = ?', (service_id,), one=True)
        if service is None:
            flash('Serviço não encontrado.', 'warning')
            return redirect(url_for('services_list'))

        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            duration_minutes = request.form.get('duration_minutes', '').strip()
            price = request.form.get('price', '').strip().replace(',', '.')
            if not name or not duration_minutes:
                flash('Nome e duração são obrigatórios.', 'danger')
            else:
                execute_db(
                    'UPDATE services SET name = ?, duration_minutes = ?, price = ? WHERE id = ?',
                    (name, int(duration_minutes), float(price or 0), service_id),
                )
                flash('Serviço atualizado com sucesso.', 'success')
                return redirect(url_for('services_list'))

        return render_template('service_form.html', service=service)

    @app.route('/services/<int:service_id>/delete', methods=['POST'])
    @login_required
    def services_delete(service_id: int):
        try:
            execute_db('DELETE FROM services WHERE id = ?', (service_id,))
            flash('Serviço removido.', 'success')
        except Exception:
            flash('Não foi possível excluir este serviço porque ele está ligado a um agendamento.', 'danger')
        return redirect(url_for('services_list'))

    # Appointments
    @app.route('/appointments')
    @login_required
    def appointments_list():
        status_filter = request.args.get('status', '').strip()
        date_filter = request.args.get('date', '').strip()

        sql = '''
            SELECT a.*, c.name AS client_name, p.name AS professional_name, s.name AS service_name,
                   s.duration_minutes, s.price
            FROM appointments a
            JOIN clients c ON c.id = a.client_id
            JOIN professionals p ON p.id = a.professional_id
            JOIN services s ON s.id = a.service_id
            WHERE 1=1
        '''
        params = []
        if status_filter:
            sql += ' AND a.status = ?'
            params.append(status_filter)
        if date_filter:
            sql += ' AND date(a.start_at) = date(?)'
            params.append(date_filter)
        sql += ' ORDER BY a.start_at DESC'

        appointments = query_db(sql, params)
        return render_template('appointments.html', appointments=appointments, status_filter=status_filter, date_filter=date_filter)

    def _load_form_choices():
        clients = query_db('SELECT id, name FROM clients ORDER BY name ASC')
        professionals = query_db("SELECT id, name FROM professionals WHERE status = 'Ativo' ORDER BY name ASC")
        services = query_db('SELECT id, name, duration_minutes, price FROM services ORDER BY name ASC')
        return clients, professionals, services

    def _check_conflict(professional_id: int, start_at: datetime, end_at: datetime, ignore_appointment_id: int | None = None) -> bool:
        # Conflito ocorre quando há sobreposição de horários para o mesmo profissional.
        sql = '''
            SELECT id, start_at, end_at
            FROM appointments
            WHERE professional_id = ?
              AND status != 'Cancelado'
              AND NOT (end_at <= ? OR start_at >= ?)
        '''
        params = [professional_id, start_at.isoformat(timespec='minutes'), end_at.isoformat(timespec='minutes')]
        if ignore_appointment_id is not None:
            sql += ' AND id != ?'
            params.append(ignore_appointment_id)
        existing = query_db(sql, params)
        return len(existing) > 0

    @app.route('/appointments/new', methods=['GET', 'POST'])
    @login_required
    def appointments_new():
        clients, professionals, services = _load_form_choices()
        if request.method == 'POST':
            client_id = int(request.form.get('client_id'))
            professional_id = int(request.form.get('professional_id'))
            service_id = int(request.form.get('service_id'))
            date_str = request.form.get('date', '').strip()
            time_str = request.form.get('time', '').strip()
            notes = request.form.get('notes', '').strip() or None

            service = query_db('SELECT * FROM services WHERE id = ?', (service_id,), one=True)
            if service is None:
                flash('Selecione um serviço válido.', 'danger')
            else:
                try:
                    start_at = datetime.fromisoformat(f'{date_str}T{time_str}')
                    end_at = start_at + timedelta(minutes=int(service['duration_minutes']))
                except ValueError:
                    flash('Data ou hora inválida.', 'danger')
                else:
                    if _check_conflict(professional_id, start_at, end_at):
                        flash('Conflito de horário: esse profissional já possui atendimento nesse período.', 'danger')
                    else:
                        execute_db(
                            '''
                            INSERT INTO appointments (client_id, professional_id, service_id, start_at, end_at, status, notes)
                            VALUES (?, ?, ?, ?, ?, 'Agendado', ?)
                            ''',
                            (
                                client_id,
                                professional_id,
                                service_id,
                                start_at.isoformat(timespec='minutes'),
                                end_at.isoformat(timespec='minutes'),
                                notes,
                            ),
                        )
                        flash('Agendamento criado com sucesso.', 'success')
                        return redirect(url_for('appointments_list'))

        return render_template('appointment_form.html', appointment=None, clients=clients, professionals=professionals, services=services)

    @app.route('/appointments/<int:appointment_id>/edit', methods=['GET', 'POST'])
    @login_required
    def appointments_edit(appointment_id: int):
        appointment = query_db('SELECT * FROM appointments WHERE id = ?', (appointment_id,), one=True)
        if appointment is None:
            flash('Agendamento não encontrado.', 'warning')
            return redirect(url_for('appointments_list'))

        clients, professionals, services = _load_form_choices()
        if request.method == 'POST':
            client_id = int(request.form.get('client_id'))
            professional_id = int(request.form.get('professional_id'))
            service_id = int(request.form.get('service_id'))
            date_str = request.form.get('date', '').strip()
            time_str = request.form.get('time', '').strip()
            status = request.form.get('status', 'Agendado').strip()
            notes = request.form.get('notes', '').strip() or None

            service = query_db('SELECT * FROM services WHERE id = ?', (service_id,), one=True)
            if service is None:
                flash('Selecione um serviço válido.', 'danger')
            else:
                try:
                    start_at = datetime.fromisoformat(f'{date_str}T{time_str}')
                    end_at = start_at + timedelta(minutes=int(service['duration_minutes']))
                except ValueError:
                    flash('Data ou hora inválida.', 'danger')
                else:
                    if status != 'Cancelado' and _check_conflict(professional_id, start_at, end_at, appointment_id):
                        flash('Conflito de horário ao editar o agendamento.', 'danger')
                    else:
                        execute_db(
                            '''
                            UPDATE appointments
                            SET client_id = ?, professional_id = ?, service_id = ?, start_at = ?, end_at = ?, status = ?, notes = ?
                            WHERE id = ?
                            ''',
                            (
                                client_id,
                                professional_id,
                                service_id,
                                start_at.isoformat(timespec='minutes'),
                                end_at.isoformat(timespec='minutes'),
                                status,
                                notes,
                                appointment_id,
                            ),
                        )
                        flash('Agendamento atualizado com sucesso.', 'success')
                        return redirect(url_for('appointments_list'))

        return render_template('appointment_form.html', appointment=appointment, clients=clients, professionals=professionals, services=services)

    @app.route('/appointments/<int:appointment_id>/status', methods=['POST'])
    @login_required
    def appointments_status(appointment_id: int):
        new_status = request.form.get('status', 'Agendado').strip()
        execute_db('UPDATE appointments SET status = ? WHERE id = ?', (new_status, appointment_id))
        flash('Status atualizado.', 'success')
        return redirect(url_for('appointments_list'))

    @app.route('/appointments/<int:appointment_id>/delete', methods=['POST'])
    @login_required
    def appointments_delete(appointment_id: int):
        execute_db('DELETE FROM appointments WHERE id = ?', (appointment_id,))
        flash('Agendamento removido.', 'success')
        return redirect(url_for('appointments_list'))

    # Reports
    @app.route('/reports')
    @login_required
    def reports():
        start_date = request.args.get('start_date', '').strip()
        end_date = request.args.get('end_date', '').strip()

        where = ['1=1']
        params = []
        if start_date:
            where.append('date(a.start_at) >= date(?)')
            params.append(start_date)
        if end_date:
            where.append('date(a.start_at) <= date(?)')
            params.append(end_date)

        where_sql = ' AND '.join(where)
        summary = query_db(
            f'''
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN a.status = 'Agendado' THEN 1 ELSE 0 END) AS agendados,
                SUM(CASE WHEN a.status = 'Concluído' THEN 1 ELSE 0 END) AS concluidos,
                SUM(CASE WHEN a.status = 'Cancelado' THEN 1 ELSE 0 END) AS cancelados,
                COALESCE(SUM(CASE WHEN a.status = 'Concluído' THEN s.price ELSE 0 END), 0) AS receita_estimada
            FROM appointments a
            JOIN services s ON s.id = a.service_id
            WHERE {where_sql}
            ''',
            params,
            one=True,
        )

        by_professional = query_db(
            f'''
            SELECT p.name AS professional_name, COUNT(*) AS total
            FROM appointments a
            JOIN professionals p ON p.id = a.professional_id
            WHERE {where_sql}
            GROUP BY p.id
            ORDER BY total DESC, p.name ASC
            ''',
            params,
        )

        by_service = query_db(
            f'''
            SELECT s.name AS service_name, COUNT(*) AS total
            FROM appointments a
            JOIN services s ON s.id = a.service_id
            WHERE {where_sql}
            GROUP BY s.id
            ORDER BY total DESC, s.name ASC
            ''',
            params,
        )

        return render_template(
            'reports.html',
            summary=summary,
            by_professional=by_professional,
            by_service=by_service,
            start_date=start_date,
            end_date=end_date,
        )

app = create_app()
if __name__ == '__main__':
    app.run(debug=True)
