document.addEventListener('DOMContentLoaded', () => {
    const source = document.getElementById('eg-chart-data');
    const status = document.getElementById('eg-chart-status');
    if (!source) return;
    if (typeof Chart === 'undefined') {
        status.textContent = 'Charts unavailable. The report tables and exports still work.';
        return;
    }
    const d = JSON.parse(source.textContent);
    const palette = ['#203754','#c2410c','#16a34a','#d97706','#64748b','#0891b2'];
    function chart(id, type, labels, values, label, color) {
        const canvas = document.getElementById(id);
        if (!canvas) return;
        new Chart(canvas, {type, data:{labels,datasets:[{label,data:values,borderColor:color,
            backgroundColor:type==='doughnut'?labels.map((_,i)=>palette[i%palette.length]):color,
            tension:0.25,pointRadius:2}]}, options:{responsive:true,maintainAspectRatio:false,
            plugins:{legend:{display:type==='doughnut',position:'bottom'}},
            ...(type==='doughnut'?{}:{scales:{y:{beginAtZero:true,ticks:{precision:label==='Bookings'?0:2}},x:{ticks:{maxTicksLimit:10}}}})}});
    }
    chart('eg-bookings','line',d.days,d.bookings,'Bookings','#203754');
    chart('eg-payments','bar',d.days,d.amounts,'Verified INR','#c2410c');
    chart('eg-booking-status','doughnut',d.booking_labels,d.booking_counts,'Bookings','#203754');
    chart('eg-support-status','doughnut',d.support_labels,d.support_counts,'Cases','#c2410c');
});
