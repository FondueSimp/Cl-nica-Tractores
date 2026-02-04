from flask_wtf import FlaskForm
from wtforms.validators import DataRequired, EqualTo
from app.models import Usuario
from wtforms import StringField, PasswordField, SubmitField, ValidationError, BooleanField

class LoginForm(FlaskForm):
    nombre_usuario = StringField('Nombre de Usuario', validators=[DataRequired()])
    contraseña = PasswordField('Contraseña', validators=[DataRequired()])
    recordarme = BooleanField('Recordarme')
    submit = SubmitField('Iniciar Sesión')

class RegistrationForm(FlaskForm):
    nombre_usuario = StringField('Nombre de Usuario', validators=[DataRequired()])
    contraseña = PasswordField('Contraseña', validators=[DataRequired()])
    confirmar_contraseña = PasswordField('Confirmar Contraseña', validators=[DataRequired(), EqualTo('contraseña', message='Las contraseñas no coinciden.')])
    submit = SubmitField('Registrarse')

    def validate_nombre_usuario(self, nombre_usuario):
        user = Usuario.query.filter_by(nombre_usuario=nombre_usuario.data).first()
        if user is not None:
            raise ValidationError('Ese nombre de usuario ya está en uso.')

