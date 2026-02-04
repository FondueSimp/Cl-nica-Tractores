// Doble click en fila para editar
document.addEventListener('DOMContentLoaded', function() {
    var table = document.querySelector('table.historial-table');
    if (!table) return;
    var urlTemplate = table.getAttribute('data-edit-url-template');
    document.querySelectorAll('.historial-table tbody tr').forEach(function(row) {
        row.style.cursor = 'pointer';
        row.addEventListener('dblclick', function(e) {
            if (e.target.closest('.action-buttons')) return;
            var serieCell = row.querySelector('td strong');
            var serie = serieCell ? serieCell.textContent.trim() : null;
            if (serie && urlTemplate) {
                var url = urlTemplate.replace('__SERIE__', encodeURIComponent(serie));
                window.location.href = url;
            }
        });
    });
});
