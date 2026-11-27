"""Grant the runtime service access to the Django schema after migrations."""

from os import environ

import psycopg
from psycopg import sql


def provision():
    owner = environ['POSTGRES_USER']
    runtime = environ['OMNI_DB_USER']
    if owner == runtime:
        raise ValueError('The runtime and migration database users must be different.')

    database = environ['POSTGRES_DB']
    role = sql.Identifier(runtime)
    with psycopg.connect(
        dbname=database,
        host=environ['POSTGRES_HOST'],
        user=owner,
        password=environ['POSTGRES_PASSWORD'],
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1 FROM pg_roles WHERE rolname = %s', (runtime,))
            command = sql.SQL('ALTER ROLE') if cursor.fetchone() else sql.SQL('CREATE ROLE')
            cursor.execute(
                sql.SQL('{} {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE '
                        'NOREPLICATION NOBYPASSRLS PASSWORD {}').format(
                    command, role, sql.Literal(environ['OMNI_DB_PASSWORD']),
                )
            )
            cursor.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(sql.Identifier(database), role))
            grants = (
                'GRANT USAGE ON SCHEMA public TO {}',
                'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}',
                'GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {}',
                'REVOKE INSERT, UPDATE, DELETE ON TABLE public.django_migrations FROM {}',
            )
            for grant in grants:
                cursor.execute(sql.SQL(grant).format(role))


if __name__ == '__main__':
    provision()
