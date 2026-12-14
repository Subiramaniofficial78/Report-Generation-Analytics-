web: gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 2 --threads 4
worker: celery -A celery_app.celery worker --loglevel=info
beat: celery -A celery_app.celery beat --loglevel=info
