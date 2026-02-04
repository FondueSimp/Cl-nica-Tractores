// UI del login: vibración por error + toggle de contraseña
document.addEventListener('DOMContentLoaded', function () {
    const loginContainer = document.querySelector('.login-container');
    const alertDanger = document.querySelector('.alert-danger');

    // Vibración si existe un mensaje de error
    if (loginContainer && alertDanger) {
        loginContainer.classList.add('shake');
        setTimeout(() => {
            loginContainer.classList.remove('shake');
        }, 500);
    }

    // Vibración si hay errores inline (compatibilidad con estilos viejos y nuevos)
    const inlineErrors = document.querySelectorAll('.login-container .field-error');
    const legacyInlineErrors = document.querySelectorAll('.login-container span[style*="color: red"]');
    if (loginContainer && !alertDanger && (inlineErrors.length > 0 || legacyInlineErrors.length > 0)) {
        loginContainer.classList.add('shake');
        setTimeout(() => {
            loginContainer.classList.remove('shake');
        }, 500);
    }

    // Toggle ver/ocultar contraseña
    const toggles = document.querySelectorAll('[data-toggle="password"]');
    toggles.forEach((btn) => {
        btn.addEventListener('click', () => {
            const targetId = btn.getAttribute('data-target');
            if (!targetId) return;

            const input = document.getElementById(targetId);
            if (!input) return;

            const icon = btn.querySelector('i');
            const showing = input.getAttribute('type') === 'text';
            input.setAttribute('type', showing ? 'password' : 'text');
            if (icon) {
                icon.classList.toggle('bi-eye', showing);
                icon.classList.toggle('bi-eye-slash', !showing);
            }
        });
    });
});
