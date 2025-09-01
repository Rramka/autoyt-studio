from flask import Flask
from .config import Config
from .extensions import db
from .routes.projects import bp as projects_bp
from .routes.tasks import bp as tasks_bp
from .routes.research import bp as research_bp
from .sse import sse_bp
import logging
from logging.handlers import RotatingFileHandler
import os

def setup_logging(app: Flask):
    """Configure logging for the application"""
    if not app.debug:
        # Create logs directory if it doesn't exist
        log_dir = os.path.dirname(app.config['LOG_FILE'])
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir)
        
        # File handler with rotation
        file_handler = RotatingFileHandler(
            app.config['LOG_FILE'],
            maxBytes=app.config['LOG_MAX_SIZE'],
            backupCount=app.config['LOG_BACKUP_COUNT']
        )
        
        # Console handler
        console_handler = logging.StreamHandler()
        
        # Formatter
        formatter = logging.Formatter(
            '%(asctime)s %(levelname)s [%(name)s:%(lineno)d] %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        # Set log level
        log_level = getattr(logging, app.config['LOG_LEVEL'])
        app.logger.setLevel(log_level)
        
        # Add handlers
        app.logger.addHandler(file_handler)
        app.logger.addHandler(console_handler)
        
        # Set Flask's logger level
        app.logger.setLevel(log_level)
        
        # Log startup message
        app.logger.info(f"AutoYT Studio starting up with log level: {app.config['LOG_LEVEL']}")

def create_app() -> Flask:
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.from_object(Config)
    
    # Setup logging
    setup_logging(app)
    
    db.init_app(app)

    with app.app_context():
        from .models import Project, Task
        from .research_models import ResearchOutput
        db.create_all()
        app.logger.info("Database tables created/verified")

    app.register_blueprint(projects_bp)
    app.register_blueprint(tasks_bp)
    app.register_blueprint(research_bp)
    app.register_blueprint(sse_bp)
    app.logger.info("All blueprints registered")

    @app.get("/")
    def index():
        from flask import render_template
        return render_template("index.html")

    return app
