from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.login_message_category = "info"

# CSRF protection for all POST/PUT/PATCH/DELETE requests. Every form in the
# templates includes {{ csrf_token() }} as a hidden field.
csrf = CSRFProtect()

# Rate limiting - in-memory storage is fine for a single-process app; swap
# storage_uri for Redis (e.g. "redis://localhost:6379") if you scale to
# multiple worker processes, since in-memory limits don't share state.
limiter = Limiter(key_func=get_remote_address, default_limits=["200 per hour"])
