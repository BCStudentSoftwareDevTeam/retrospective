import os
import pprint

from flask import Flask, render_template
from app.logic.config import load_config_files
from app.logic.syncGithubData import GitHubSync
from app.logic.importGithubData import GitHub


# Initialize our application
app = Flask(__name__, template_folder="templates")
app.jinja_env.add_extension('jinja2.ext.loopcontrols')

app.env = os.environ.get('APP_ENV', 'production')
load_config_files(app)
print (" * Environment:", app.env)
# set the secret key after configuration is set up
app.secret_key = app.config['secret_key']

######### Blueprints #########
from app.controllers import main_bp as main_bp
app.register_blueprint(main_bp)

with app.app_context():
    github = GitHub()
    githubSync = GitHubSync(github)

    githubSync.syncInBackground()