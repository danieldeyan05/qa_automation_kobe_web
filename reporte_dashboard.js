/* Dashboard ejecutivo TRD Global para el report.html de pytest-html.
 * Lo inyecta conftest.py (pytest_html_results_summary) dentro del reporte autocontenido.
 * CONFIG se define antes de este archivo con: cliente, ambiente, plataforma, fecha, duracion, iconos. */
// true = informe compacto (como Multicines): sin resumen/donut, sin filtros, sin botón de descarga
const MODO_COMPACTO = true;

function abrirModalVideo(src) {
    let modal = document.getElementById('video-modal');
    if (modal && modal.parentElement !== document.body) {
        document.body.appendChild(modal);
    }
    const video = document.getElementById('video-modal__player');
    video.src = src;
    modal.classList.add('open');
    video.play().catch(e => console.log('Error reproduciendo video:', e));
}
function cerrarModalVideo() {
    const modal = document.getElementById('video-modal');
    const video = document.getElementById('video-modal__player');
    if (video) video.pause();
    if (modal) modal.classList.remove('open');
}
document.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') cerrarModalVideo(); });

function openLightbox(imgSrc) {
    let modal = document.getElementById('lightboxModal');
    let modalImg = document.getElementById('lightboxImg');
    if (!modal) {
        const modalHTML = `
        <div id="lightboxModal" class="lightbox-modal" onclick="closeLightbox()" style="display:none; position:fixed; z-index:99999; top:0; left:0; width:100%; height:100%; background:rgba(15,23,42,0.85); backdrop-filter:blur(4px); justify-content:center; align-items:center;">
            <span class="lightbox-close" style="position:absolute; top:20px; right:30px; color:#fff; font-size:2.5rem; font-weight:bold; cursor:pointer;">&times;</span>
            <img class="lightbox-content" id="lightboxImg" style="max-width:90%; max-height:90vh; border-radius:8px; background:#fff;">
        </div>`;
        document.body.insertAdjacentHTML('beforeend', modalHTML);
        modal = document.getElementById('lightboxModal');
        modalImg = document.getElementById('lightboxImg');
    }
    modal.style.display = 'flex';
    modalImg.src = imgSrc;
}
function closeLightbox() {
    const modal = document.getElementById('lightboxModal');
    if (modal) modal.style.display = 'none';
}

function limpiarNombresPrueba() {
    document.querySelectorAll('#results-table td.col-testId').forEach(td => {
        if (td.dataset.limpio === '1') return;
        const raw = td.textContent.trim();
        // nodeid = archivo::test[::setup|teardown]: en filas de setup/teardown (omitido o fallido) el nombre es el anterior
        const partes = raw.split('::');
        let soloNombre = partes.pop();
        if (/^(setup|teardown)$/.test(soloNombre) && partes.length) soloNombre = partes.pop();
        const bonito = soloNombre
            .replace(/^test_/, '')
            .replace(/[\[\]']/g, ' ')
            .replace(/_/g, ' ')
            .trim();
        const capitalizado = bonito.charAt(0).toUpperCase() + bonito.slice(1);
        td.dataset.raw = raw;
        td.textContent = capitalizado;
        td.title = raw;
        td.dataset.limpio = '1';
    });
}

function limpiarTextosSobrantes() {
    document.querySelectorAll("body > p").forEach(el => {
        const txt = el.textContent || "";
        if (txt.includes("Report generated on") || txt.includes("pytest-html v")) {
            el.style.setProperty("display", "none", "important");
        }
    });
}

function renombrarEncabezadosNativos() {
    document.querySelectorAll("#results-table th").forEach(th => {
        const txt = th.textContent.trim();
        if (txt === "Result") th.textContent = "#";
        else if (txt === "Test") th.textContent = "PRUEBA";
        else if (txt === "Duration") th.textContent = "DURACIÓN";
    });
}

function construirTopBarYRunInfo() {
    if (document.querySelector(".top-bar")) return;

    const topBarHTML = `
    <div class="top-bar">
        <div class="top-bar-brand-box">
            <span class="brand-trd">TRD</span>
            <span class="brand-sub">GLOBAL</span>
        </div>
        <span class="top-bar-title">PROYECTOS CORPORATIVOS</span>
    </div>
    <div class="run-info-row">
        <div class="run-info-pills">
            <span class="info-pill">📅 Ejecución: <strong>${CONFIG.fecha}</strong></span>
            <span class="info-pill">🕐 Duración: <strong>${CONFIG.duracion}</strong></span>
        </div>
        <button type="button" class="download-btn" id="download-report-btn">
            <svg width="17" height="17" viewBox="0 0 24 24"><path d="M12 3v10m0 0l-4-4m4 4l4-4" stroke="black" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M4 17v2a2 2 0 002 2h12a2 2 0 002-2v-2" stroke="black" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Descargar Reporte
        </button>
    </div>`;

    document.body.insertAdjacentHTML("afterbegin", topBarHTML);
    if (MODO_COMPACTO) document.getElementById("download-report-btn")?.remove();
}

function habilitarDescarga() {
    const btn = document.getElementById("download-report-btn");
    if (!btn || btn.dataset.wired) return;
    btn.dataset.wired = "true";
    btn.addEventListener("click", () => {
        const html = "<!DOCTYPE html>\n" + document.documentElement.outerHTML;
        const blob = new Blob([html], { type: "text/html" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `reporte_${CONFIG.cliente}_${new Date().toISOString().slice(0, 10)}.html`.toLowerCase();
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
    });
}

function contarResultados() {
    const leer = (clase) => {
        const span = document.querySelector(`.controls .filters span.${clase}`);
        if (!span) return 0;
        const n = parseInt(span.textContent.trim(), 10);
        return Number.isNaN(n) ? 0 : n;
    };
    const passed = leer('passed');
    const failed = leer('failed') + leer('error');
    const skipped = leer('skipped') + leer('xfailed');
    const warning = leer('rerun') + leer('xpassed');
    return { passed, failed, skipped, warning };
}

function construirDashboard() {
    if (document.querySelector(".custom-dashboard-wrapper")) return true;
    const tabla = document.querySelector("#results-table");
    if (!tabla) return false;

    construirTopBarYRunInfo();
    habilitarDescarga();

    let { passed, failed, skipped, warning } = contarResultados();
    let total = passed + failed + skipped + warning || 1;
    let pPct = (passed / total) * 100;
    let fPct = (failed / total) * 100;
    let sPct = (skipped / total) * 100;
    let gradient = `conic-gradient(#69e0b4 0% ${pPct}%, #f25f5c ${pPct}% ${pPct + fPct}%, #8e9aaf ${pPct + fPct}% ${pPct + fPct + sPct}%, #f4a261 ${pPct + fPct + sPct}% 100%)`;

    const dashboardHTML = `
    <div class="custom-dashboard-wrapper">
        <div class="corporate-env-card">
            <div class="env-card-header">📌 METADATA EJECUCIÓN DE LAS PRUEBAS</div>
            <div class="env-card-grid">
                <div class="env-item"><span class="env-label">Proyecto</span><span class="env-value">${CONFIG.cliente}</span></div>
                <div class="env-item"><span class="env-label">Suite</span><span class="env-value">${CONFIG.suite}</span></div>
                <div class="env-item"><span class="env-label">Ambiente</span><span class="env-value">${CONFIG.ambiente}</span></div>
                <div class="env-item"><span class="env-label">Plataforma</span><span class="env-value">${CONFIG.plataforma} / Playwright</span></div>
            </div>
        </div>
        <div class="custom-summary-container">
            <div class="custom-summary-header">RESUMEN GENERAL</div>
            <div class="custom-summary-body">
                <div class="total-tests-box">
                    <div class="total-tests-num">${total}</div>
                    <div class="total-tests-label">Total de<br/>pruebas</div>
                </div>
                <div class="custom-chart">
                    <div class="donut" style="background: ${gradient};"></div>
                    <div class="donut-gap"></div>
                </div>
                <div class="custom-stats">
                    <div class="stat-box"><div class="stat-line bg-passed"></div><div class="stat-data"><div class="stat-num">${passed}</div><div class="stat-label">APROBADO</div></div></div>
                    <div class="stat-box"><div class="stat-line bg-failed"></div><div class="stat-data"><div class="stat-num">${failed}</div><div class="stat-label">FALLADO</div></div></div>
                    <div class="stat-box"><div class="stat-line bg-skipped"></div><div class="stat-data"><div class="stat-num">${skipped}</div><div class="stat-label">OMITIDO</div></div></div>
                    <div class="stat-box"><div class="stat-line bg-warning"></div><div class="stat-data"><div class="stat-num">${warning}</div><div class="stat-label">ADVERTENCIA</div></div></div>
                </div>
            </div>
        </div>
    </div>`;

    tabla.insertAdjacentHTML("beforebegin", dashboardHTML);
    if (MODO_COMPACTO) document.querySelector(".custom-summary-container")?.remove();
    return true;
}

function reubicarFiltros() {
    const controls = document.querySelector('.controls');
    const tabla = document.querySelector('#results-table');
    if (controls && tabla && controls.nextElementSibling !== tabla) {
        tabla.parentNode.insertBefore(controls, tabla);
    }
}

function conectarFiltrosReales() {
    document.querySelectorAll('.controls .filters span').forEach(span => {
        if (span.dataset.wired === '1') return;
        span.dataset.wired = '1';
        span.addEventListener('click', () => {
            const input = span.previousElementSibling;
            if (input && input.matches('input.filter') && !input.disabled) {
                input.click();
            }
        });
    });
}

const ETIQUETAS_FILTRO = {
    passed: { icono: CONFIG.iconos.passed, texto: 'Aprobado' },
    failed: { icono: CONFIG.iconos.failed, texto: 'Fallido' },
    skipped: { icono: CONFIG.iconos.skipped, texto: 'Omitido' },
    rerun: { icono: CONFIG.iconos.warning, texto: 'Advertencia' },
    xpassed: { icono: CONFIG.iconos.warning, texto: 'Advertencia' },
};

function actualizarBotonTodos() {
    const filtersContainer = document.querySelector('.controls .filters');
    if (!filtersContainer) return;

    let totalSpan = filtersContainer.querySelector('.filter-all');
    const stats = contarResultados();
    const totalCount = stats.passed + stats.failed + stats.skipped + stats.warning;

    if (!totalSpan) {
        totalSpan = document.createElement('span');
        totalSpan.className = 'filter-all';
        totalSpan.style.cursor = 'pointer';
        totalSpan.addEventListener('click', () => {
            document.querySelectorAll('.controls .filters input.filter').forEach(input => {
                if (!input.checked && !input.disabled) {
                    input.click();
                }
            });
        });
        filtersContainer.insertBefore(totalSpan, filtersContainer.firstChild);
    }
    totalSpan.innerHTML = `🌐 ${totalCount} Todos`;
}

function traducirEtiquetasFiltro() {
    document.querySelectorAll('.controls .filters span').forEach(span => {
        if (span.classList.contains('filter-all')) return;
        if (span.dataset.traducido === '1') return;
        const clave = [...span.classList].find(c => ETIQUETAS_FILTRO[c]);
        if (!clave) return;
        const match = span.textContent.match(/(\d+)/);
        const numero = match ? match[1] : '0';
        const info = ETIQUETAS_FILTRO[clave];
        span.innerHTML = `${info.icono} ${numero} ${info.texto}`;
        span.dataset.traducido = '1';
        // rerun y xpassed se rotulan igual ("Advertencia"): xpassed solo se muestra si tiene resultados
        if (clave === 'xpassed' && numero === '0') span.style.setProperty('display', 'none', 'important'); // el CSS usa !important
    });
}

function ocultarLogsVacios() {
    // pytest-html pinta "No log output captured." en una caja oscura en cada test sin log (los aprobados).
    // Los logs con contenido (la excepción original de un fallo) se dejan visibles.
    document.querySelectorAll('#results-table div.log').forEach(log => {
        if (log.textContent.trim() !== 'No log output captured.') return;
        const envoltorio = log.closest('.logwrapper') || log;
        envoltorio.style.setProperty('display', 'none', 'important');
    });
}

function asegurarColspanExtra() {
    document.querySelectorAll('#results-table tr.extras-row td.extra').forEach(td => {
        td.setAttribute('colspan', '7');
    });
}

function duracionEnSegundos() {
    // pytest-html muestra hh:mm:ss; el informe de Multicines usa segundos (106s)
    document.querySelectorAll('#results-table td.col-duration').forEach(td => {
        const m = td.textContent.trim().match(/^(\d+):(\d{2}):(\d{2})/);
        if (m) td.textContent = `${(+m[1]) * 3600 + (+m[2]) * 60 + (+m[3])}s`;
    });
}

function numerarFilas() {
    document.querySelectorAll('#results-table tr.collapsible').forEach((tr, i) => {
        const td = tr.querySelector('td.col-result');
        if (td && td.textContent !== String(i + 1)) td.textContent = String(i + 1);
    });
}

function refrescarUI() {
    document.body.classList.toggle('informe-compacto', MODO_COMPACTO);
    limpiarTextosSobrantes();
    renombrarEncabezadosNativos();
    limpiarNombresPrueba();
    construirDashboard();
    reubicarFiltros();
    actualizarBotonTodos();
    conectarFiltrosReales();
    traducirEtiquetasFiltro();
    asegurarColspanExtra();
    ocultarLogsVacios();
    numerarFilas();
    duracionEnSegundos();
}

// pytest-html 4 pinta la tabla con JS y la vuelve a pintar al ordenar/filtrar. En vez de un setInterval
// eterno, se observa el DOM y se refresca (agrupado en un frame) solo cuando algo cambia. El observador se
// desconecta mientras refrescarUI toca el DOM, para que sus propios cambios no lo vuelvan a disparar.
let refrescoPendiente = false;
const observador = new MutationObserver(programarRefresco);

function observar() {
    observador.observe(document.body, { childList: true, subtree: true, characterData: true });
}

function programarRefresco() {
    if (refrescoPendiente) return;
    refrescoPendiente = true;
    requestAnimationFrame(() => {
        refrescoPendiente = false;
        observador.disconnect();
        try {
            refrescarUI();
        } finally {
            observar();
        }
    });
}

window.addEventListener("DOMContentLoaded", () => {
    refrescarUI();
    observar();
});
