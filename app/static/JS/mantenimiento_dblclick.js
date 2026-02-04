// Doble clic en filas de servicios para editar

document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.historial-table tbody tr[data-id]').forEach(function (row) {
        row.style.cursor = 'pointer';
        row.title = 'Doble click para editar servicio';
        row.addEventListener('dblclick', function () {
            const id = row.getAttribute('data-id');
            if (id) {
                // Detectar desde qué lista estamos para armar la URL correcta
                let source = window.location.pathname;
                let baseEdit = '';
                if (source.includes('asignados')) {
                    baseEdit = '/tractores/mantenimientos/editar/' + id + '?source=mantenimientos.lista_asignados';
                } else if (source.includes('pendientes')) {
                    baseEdit = '/tractores/mantenimientos/editar/' + id + '?source=mantenimientos.lista_pendientes';
                } else if (source.includes('curso')) {
                    baseEdit = '/tractores/mantenimientos/editar/' + id + '?source=mantenimientos.lista_curso';
                } else if (source.includes('completados')) {
                    baseEdit = '/tractores/mantenimientos/editar/' + id + '?source=mantenimientos.lista_completados';
                } else if (source.includes('cancelados')) {
                    baseEdit = '/tractores/mantenimientos/editar/' + id + '?source=mantenimientos.lista_cancelados';
                } else {
                    baseEdit = '/tractores/mantenimientos/editar/' + id;
                }
                window.location.href = baseEdit;
            }
        });
    });
});
