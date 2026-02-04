// 1. Definición de colores base (fuera de la función para ser global)
const baseColors = [
    'rgba(54, 162, 235, 0.7)',  // Azul (Línea Mensual)
    'rgba(255, 99, 132, 0.7)',  // Rojo
    'rgba(255, 206, 86, 0.7)',  // Amarillo (Barra Anual)
    'rgba(75, 192, 192, 0.7)',  // Verde
    'rgba(153, 102, 255, 0.7)', // Púrpura (Mantenimiento)
    'rgba(255, 159, 64, 0.7)',  // Naranja (Otros Servicios)
    'rgba(192, 192, 192, 0.7)', // Gris
    'rgba(201, 203, 207, 0.7)'  // Otro Gris
];

/**
 * Función principal que toma los datos de Jinja2 e inicializa los gráficos de Chart.js.
 * @param {Array} servicesByTimeData - Datos para el gráfico de línea (mensual).
 * @param {Array} servicesByYearData - Datos para el gráfico de barra vertical (anual).
 * @param {Array} typeLabels - Etiquetas de categorías para el gráfico de tipo.
 * @param {Array} typeDataMantenimiento - Datos de conteo para Mantenimiento.
 * @param {Array} typeDataOservicios - Datos de conteo para Otros Servicios.
 */
function createCharts(
    servicesByTimeData,
    servicesByYearData,
    typeLabels,
    typeDataMantenimiento,
    typeDataOservicios
) {
    // Asegurarse de que Chart esté disponible
    if (typeof Chart === 'undefined') {
        console.error("Chart.js no está cargado. Asegúrate de incluir el CDN antes de este script.");
        return;
    }

    // ==========================================================
    // GRÁFICO 1: TENDENCIA MENSUAL (LÍNEA)
    // ==========================================================
    if (servicesByTimeData.length > 0) {
        const labels = servicesByTimeData.map(d => {
            // Formato de 'YYYY-MM' a 'MM/YY'
            const parts = d.periodo.split('-');
            return `${parts[1]}/${parts[0].slice(-2)}`;
        });
        const data = servicesByTimeData.map(d => d.total);

        new Chart(document.getElementById('timeChart'), {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Total de Servicios',
                    data: data,
                    borderColor: baseColors[0].replace('0.7', '1'), 
                    backgroundColor: baseColors[0].replace('0.7', '0.2'), 
                    fill: true,
                    tension: 0.3 
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    title: {
                        display: true,
                        text: 'Tendencia Mensual',
                        font: { size: 16 }
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        title: {
                            display: true,
                            text: 'Cantidad de Servicios'
                        }
                    }
                }
            }
        });
    }

    // ==========================================================
    // GRÁFICO 2: CONTEO ANUAL (BARRA VERTICAL)
    // ==========================================================
    if (servicesByYearData.length > 0) {
        const labels = servicesByYearData.map(d => d.periodo);
        const data = servicesByYearData.map(d => d.total);
        
        const barColor = baseColors[2].replace('0.7', '1'); 

        new Chart(document.getElementById('yearChart'), {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Total de Servicios',
                    data: data,
                    backgroundColor: barColor,
                    borderColor: barColor.replace('0.7', '1'),
                    borderWidth: 1,
                    borderRadius: 5
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    title: {
                        display: true,
                        text: 'Conteo Anual de Servicios',
                        font: { size: 16 }
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        title: {
                            display: true,
                            text: 'Cantidad de Servicios'
                        }
                    }
                }
            }
        });
    }

    // ==========================================================
    // GRÁFICO 3: DISTRIBUCIÓN POR TIPO (BARRA HORIZONTAL AGRUPADA)
    // ==========================================================
    if (typeLabels.length > 0) {
        const colorMantenimiento = baseColors[4].replace('0.7', '1'); 
        const colorOservicios = baseColors[5].replace('0.7', '1'); 

        new Chart(document.getElementById('typeChart'), {
            type: 'bar', 
            data: {
                labels: typeLabels,
                datasets: [
                    {
                        label: 'Servicios Tractores',
                        data: typeDataMantenimiento,
                        backgroundColor: colorMantenimiento,
                        borderColor: colorMantenimiento.replace('1', '1.2'),
                        borderWidth: 1
                    },
                    {
                        label: 'Otros Servicios',
                        data: typeDataOservicios,
                        backgroundColor: colorOservicios,
                        borderColor: colorOservicios.replace('1', '1.2'),
                        borderWidth: 1
                    }
                ]
            },
            options: {
                indexAxis: 'y', // Configura el gráfico como Horizontal
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { 
                        display: true,
                        position: 'bottom' // Muestra leyenda de desglose
                    },
                    title: {
                        display: true,
                        text: 'Servicios por Tipo',
                        font: { size: 16 }
                    }
                },
                scales: {
                    x: {
                        stacked: true, // Agrupa las barras horizontalmente
                        beginAtZero: true,
                        title: {
                            display: true,
                            text: 'Cantidad de Servicios'
                        }
                    },
                    y: {
                        stacked: true, // Agrupa las barras
                        title: {
                            display: true,
                            text: 'Tipo de Servicio'
                        }
                    }
                }
            }
        });
    }
}