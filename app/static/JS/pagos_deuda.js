// JS específico para pagos_deuda
document.addEventListener('DOMContentLoaded', function(){
	// Aplicar ancho desde data-width para evitar inline style con expresiones Jinja
	document.querySelectorAll('.progress-bar-enhanced[data-width]').forEach(function(el){
		var pct = parseFloat(el.getAttribute('data-width'));
		if (!isNaN(pct)) {
			if (pct > 100) pct = 100;
			if (pct < 0) pct = 0;
			el.style.width = pct + '%';
		}
	});
});
