from __future__ import annotations

import argparse
import os
import sys
from contextlib import closing
from datetime import date, datetime
from typing import Any, Dict, Optional

import pymysql
import uvicorn
from fastapi import FastAPI, HTTPException, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field


def get_env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or value == '':
        return default
    return int(value)


DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': get_env_int('DB_PORT', 3306),
    'user': os.getenv('DB_USER', 'wyf'),
    'password': os.getenv('DB_PASSWORD', '123456'),
    'db': os.getenv('DB_NAME', 'cow_information'),
    'charset': 'utf8mb4',
}


app = FastAPI(title='Cow Identification Database API')
app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)


class CowBase(BaseModel):
    name: str
    age: int
    breed: str
    milk_production: float = Field(alias='milkProduction')
    health_status: str = Field(alias='healthStatus')
    last_check: date = Field(alias='lastCheck')
    notes: str = ''

    model_config = ConfigDict(populate_by_name=True)


class CowCreate(CowBase):
    id: str


class CowUpdate(BaseModel):
    name: Optional[str] = None
    age: Optional[int] = None
    breed: Optional[str] = None
    milk_production: Optional[float] = Field(default=None, alias='milkProduction')
    health_status: Optional[str] = Field(default=None, alias='healthStatus')
    last_check: Optional[date] = Field(default=None, alias='lastCheck')
    notes: Optional[str] = None

    model_config = ConfigDict(populate_by_name=True)


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Any, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            'success': False,
            'error': exc.status_code,
            'message': exc.detail,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Any, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            'success': False,
            'error': status.HTTP_422_UNPROCESSABLE_ENTITY,
            'message': 'Request validation failed',
            'details': exc.errors(),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_: Any, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            'success': False,
            'error': status.HTTP_500_INTERNAL_SERVER_ERROR,
            'message': f'Internal server error: {exc}',
        },
    )


def get_db_connection() -> pymysql.Connection:
    try:
        return pymysql.connect(**DB_CONFIG)
    except pymysql.err.OperationalError as exc:
        print(f'Database connection failed: {exc}')
        print('\nPlease check your MySQL credentials and permissions.')
        print('You can specify database connection parameters using command-line arguments:')
        print('  --db-host: Database host (default: localhost)')
        print('  --db-port: Database port (default: 3306)')
        print('  --db-user: Database user (default: wyf)')
        print('  --db-password: Database password (default: 123456)')
        print('  --db-name: Database name (default: cow_information)')
        print('\nExample:')
        print('  python database_api.py --db-password your_mysql_password')
        sys.exit(1)


def serialize_value(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def serialize_cow(cow: Dict[str, Any]) -> Dict[str, Any]:
    return {key: serialize_value(value) for key, value in cow.items()}


def fetch_cow_or_404(cursor: pymysql.cursors.DictCursor, cow_id: str) -> Dict[str, Any]:
    cursor.execute('SELECT * FROM cows WHERE id = %s', (cow_id,))
    cow = cursor.fetchone()
    if not cow:
        raise HTTPException(status_code=404, detail=f'Cow with id {cow_id} not found')
    return cow


def init_database() -> None:
    with closing(get_db_connection()) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                '''
                CREATE TABLE IF NOT EXISTS cows (
                    id VARCHAR(20) PRIMARY KEY,
                    name VARCHAR(50) NOT NULL,
                    age INT NOT NULL,
                    breed VARCHAR(50) NOT NULL,
                    milk_production FLOAT NOT NULL,
                    health_status VARCHAR(20) NOT NULL,
                    last_check DATE NOT NULL,
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
                '''
            )
        connection.commit()
        print('Database tables initialized successfully')


def init_test_data() -> None:
    test_cows = [
        ('COW-2023-001', 'Huahua', 4, 'Holstein', 32.5, 'healthy', '2023-06-15', 'High milk yield and calm temperament'),
        ('COW-2023-002', 'Duoduo', 3, 'Jersey', 28.3, 'healthy', '2023-06-18', 'Good milk quality'),
        ('COW-2023-003', 'Niuniu', 5, 'Holstein', 30.1, 'needs_observation', '2023-06-20', 'Reduced appetite recently'),
        ('COW-2023-004', 'Xiaohei', 2, 'Ayrshire', 25.7, 'healthy', '2023-06-22', 'Young cow in growth stage'),
        ('COW-2023-005', 'Xiaobai', 6, 'Holstein', 35.2, 'healthy', '2023-06-25', 'Excellent milk production'),
        ('COW-2023-006', 'Xiaohong', 3, 'Jersey', 27.8, 'healthy', '2023-06-28', 'Active and social'),
        ('COW-2023-007', 'Xiaoqiang', 5, 'Simmental', 29.5, 'needs_observation', '2023-07-01', 'Reduced movement recently'),
        ('COW-2023-008', 'Xiaomei', 4, 'Holstein', 33.1, 'healthy', '2023-07-04', 'Easy to identify visually'),
        ('COW-2023-009', 'Dazhuang', 7, 'Charolais', 31.7, 'healthy', '2023-07-07', 'Strong build and stable output'),
        ('COW-2023-010', 'Xiaorou', 2, 'Jersey', 24.3, 'healthy', '2023-07-10', 'Gentle temperament'),
    ]

    with closing(get_db_connection()) as connection:
        with connection.cursor() as cursor:
            cursor.execute('SELECT COUNT(*) FROM cows')
            count = cursor.fetchone()[0]
            if count == 0:
                cursor.executemany(
                    'INSERT INTO cows (id, name, age, breed, milk_production, health_status, last_check, notes) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)',
                    test_cows,
                )
                connection.commit()
                print('Test data inserted successfully')

@app.get('/api/cows')
def get_all_cows() -> Dict[str, Any]:
    with closing(get_db_connection()) as connection:
        with connection.cursor(pymysql.cursors.DictCursor) as cursor:
            cursor.execute('SELECT * FROM cows')
            cows = [serialize_cow(cow) for cow in cursor.fetchall()]
    return {
        'success': True,
        'count': len(cows),
        'cows': cows,
    }


@app.get('/api/cows/{cow_id}')
def get_cow(cow_id: str) -> Dict[str, Any]:
    with closing(get_db_connection()) as connection:
        with connection.cursor(pymysql.cursors.DictCursor) as cursor:
            cow = serialize_cow(fetch_cow_or_404(cursor, cow_id))
    return {
        'success': True,
        'cow': cow,
    }


@app.post('/api/cows', status_code=status.HTTP_201_CREATED)
def create_cow(cow: CowCreate) -> Dict[str, Any]:
    cow_data = cow.model_dump(by_alias=False)

    with closing(get_db_connection()) as connection:
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    'INSERT INTO cows (id, name, age, breed, milk_production, health_status, last_check, notes) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)',
                    (
                        cow_data['id'],
                        cow_data['name'],
                        cow_data['age'],
                        cow_data['breed'],
                        cow_data['milk_production'],
                        cow_data['health_status'],
                        cow_data['last_check'],
                        cow_data['notes'],
                    ),
                )
            connection.commit()
        except pymysql.IntegrityError as exc:
            raise HTTPException(status_code=400, detail=f"Cow with id {cow_data['id']} already exists") from exc

    return {
        'success': True,
        'message': 'Cow created successfully',
        'cow': {
            **cow.model_dump(by_alias=True),
            'lastCheck': cow.last_check.isoformat(),
        },
    }


@app.put('/api/cows/{cow_id}')
def update_cow(cow_id: str, cow_update: CowUpdate) -> Dict[str, Any]:
    update_data = cow_update.model_dump(exclude_unset=True, by_alias=False)

    if not update_data:
        return {
            'success': True,
            'message': 'No fields to update',
        }

    with closing(get_db_connection()) as connection:
        with connection.cursor(pymysql.cursors.DictCursor) as cursor:
            fetch_cow_or_404(cursor, cow_id)

            update_fields = [f'{field} = %s' for field in update_data.keys()]
            update_values = list(update_data.values())
            update_values.append(cow_id)

            cursor.execute(
                f"UPDATE cows SET {', '.join(update_fields)} WHERE id = %s",
                tuple(update_values),
            )
            updated_cow = serialize_cow(fetch_cow_or_404(cursor, cow_id))

        connection.commit()

    return {
        'success': True,
        'message': 'Cow updated successfully',
        'cow': updated_cow,
    }


@app.delete('/api/cows/{cow_id}')
def delete_cow(cow_id: str) -> Dict[str, Any]:
    with closing(get_db_connection()) as connection:
        with connection.cursor() as cursor:
            cursor.execute('SELECT id FROM cows WHERE id = %s', (cow_id,))
            cow = cursor.fetchone()
            if not cow:
                raise HTTPException(status_code=404, detail=f'Cow with id {cow_id} not found')

            cursor.execute('DELETE FROM cows WHERE id = %s', (cow_id,))
        connection.commit()

    return {
        'success': True,
        'message': f'Cow with id {cow_id} deleted successfully',
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Cow Identification Database API')
    parser.add_argument('--host', type=str, default=os.getenv('APP_HOST', '0.0.0.0'), help='Host address')
    parser.add_argument('--port', type=int, default=get_env_int('APP_PORT', 6003), help='Port number')
    parser.add_argument('--reload', action='store_true', help='Run with auto reload')
    parser.add_argument('--db-host', type=str, default=DB_CONFIG['host'], help='Database host')
    parser.add_argument('--db-port', type=int, default=DB_CONFIG['port'], help='Database port')
    parser.add_argument('--db-user', type=str, default=DB_CONFIG['user'], help='Database user')
    parser.add_argument('--db-password', type=str, default=DB_CONFIG['password'], help='Database password')
    parser.add_argument('--db-name', type=str, default=DB_CONFIG['db'], help='Database name')
    return parser.parse_args()


def update_db_config(args: argparse.Namespace) -> None:
    DB_CONFIG['host'] = args.db_host
    DB_CONFIG['port'] = args.db_port
    DB_CONFIG['user'] = args.db_user
    DB_CONFIG['password'] = args.db_password
    DB_CONFIG['db'] = args.db_name


if __name__ == '__main__':
    args = parse_args()
    update_db_config(args)

    print('Initializing database...')
    init_database()

    print('Initializing test data...')
    init_test_data()

    print(f'Starting Database API server on {args.host}:{args.port}')
    print('API endpoints:')
    print('  GET /api/cows - Get all cows')
    print('  GET /api/cows/{cow_id} - Get a specific cow')
    print('  POST /api/cows - Create a new cow')
    print('  PUT /api/cows/{cow_id} - Update a cow')
    print('  DELETE /api/cows/{cow_id} - Delete a cow')

    uvicorn.run(app, host=args.host, port=args.port, reload=args.reload)


