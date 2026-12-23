from flask import render_template
from app.controllers import main_bp

@main_bp.route('/main/')
def populate():
    comment = "it works"
    return render_template("landingPage.html", comment= comment)