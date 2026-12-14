"""WTForms definitions for authentication, scheduling, widgets, and email delivery."""

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    FloatField,
    IntegerField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Email, EqualTo, Length, NumberRange, Optional


class LoginForm(FlaskForm):
    username = StringField("Username or Email", validators=[DataRequired(), Length(min=2, max=120)])
    password = PasswordField("Password", validators=[DataRequired()])
    remember = BooleanField("Remember Me")
    submit = SubmitField("Sign In")


class RegisterForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=80)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=120)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=6, max=128)])
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Create Account")


class ScheduleForm(FlaskForm):
    name = StringField("Schedule Name", validators=[DataRequired(), Length(min=2, max=100)])
    template_id = SelectField("Report Template", coerce=int, validators=[DataRequired()])
    format = SelectField(
        "Output Format",
        choices=[("pdf", "PDF"), ("excel", "Excel"), ("csv", "CSV"), ("json", "JSON")],
        default="pdf",
        validators=[DataRequired()],
    )
    frequency = SelectField(
        "Frequency",
        choices=[("once", "Once"), ("daily", "Daily"), ("weekly", "Weekly"), ("monthly", "Monthly")],
        default="daily",
        validators=[DataRequired()],
    )
    time = StringField("Run Time (UTC HH:MM)", default="09:00", validators=[DataRequired()])
    day_of_week = SelectField(
        "Day of Week (Weekly)",
        coerce=int,
        choices=[
            (0, "Monday"),
            (1, "Tuesday"),
            (2, "Wednesday"),
            (3, "Thursday"),
            (4, "Friday"),
            (5, "Saturday"),
            (6, "Sunday"),
        ],
        default=0,
        validators=[Optional()],
    )
    day_of_month = IntegerField(
        "Day of Month (Monthly 1-31)",
        default=1,
        validators=[Optional(), NumberRange(min=1, max=31)],
    )
    recipient_emails = TextAreaField(
        "Recipient Emails (comma-separated)",
        validators=[Optional(), Length(max=1000)],
    )
    is_active = BooleanField("Active", default=True)
    submit = SubmitField("Save Schedule")


class SendEmailForm(FlaskForm):
    recipients = StringField(
        "Recipients (comma-separated)",
        validators=[DataRequired(), Length(max=500)],
    )
    subject = StringField("Subject", validators=[Optional(), Length(max=200)])
    body = TextAreaField("Message", validators=[Optional(), Length(max=2000)])
    submit = SubmitField("Send Report")


class AnalyticsEntryForm(FlaskForm):
    metric_name = StringField("Metric Name", validators=[DataRequired(), Length(max=100)])
    metric_value = FloatField("Metric Value", validators=[DataRequired()])
    dimension = StringField("Dimension", validators=[DataRequired(), Length(max=100)])
    dimension_value = StringField("Dimension Value", validators=[DataRequired(), Length(max=200)])
    date = DateField("Date", validators=[DataRequired()])
    submit = SubmitField("Record Metric")
