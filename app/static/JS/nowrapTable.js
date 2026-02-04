// Aplica el estilo para que las tablas .nowrap-table muestren el texto en una sola línea sin cortes
(function() {
    var style = document.createElement('style');
    style.innerHTML = `
        .nowrap-table th, .nowrap-table td {
            white-space: nowrap !important;
            overflow: auto !important;
            text-overflow: unset !important;
            max-width: none !important;
        }
    `;
    document.head.appendChild(style);
})();
