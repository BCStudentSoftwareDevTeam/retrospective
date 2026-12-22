import os
import pprint

from flask import Flask, render_template
from app.logic.config import load_config_files