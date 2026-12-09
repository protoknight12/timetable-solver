// Print view (solve/_pdf_fallback.html): shrink each .fit-page block so it fills at most
// one A4 landscape sheet, then open the print dialog.
//
// The print view uses the same stylesheet on screen and on paper, so a block laid out
// here at the printable width has the height it will have on paper. CSS zoom (Chrome,
// Edge, Firefox 126+) shrinks the layout itself, so the browser paginates the smaller
// size; a transform would only shrink the picture and still spill onto a second sheet.
// The block is laid out wider by 1/zoom, so after zooming it still spans the page.
(() => {
  const PAGE_W_MM = 277; // A4 landscape 297 mm minus the 1 cm padding on each side
  const PAGE_H_MM = 184; // 210 mm minus the padding, with 6 mm spare for print rounding
  const mm = (() => {
    const probe = document.createElement("div");
    probe.style.cssText = "position:absolute;visibility:hidden;width:100mm";
    document.body.append(probe);
    const px = probe.getBoundingClientRect().width / 100;
    probe.remove();
    return px;
  })();

  // Height on screen of the block zoomed to `zoom` and laid out to span the page width.
  // Measured with the zoom applied, not computed: borders and text do not shrink
  // exactly in proportion (hairlines stay one device pixel), so on the 27-class
  // overview the computed height was ~10 % short.
  function heightAt(block, zoom) {
    block.style.width = `${PAGE_W_MM / zoom}mm`;
    block.style.zoom = String(zoom);
    return block.getBoundingClientRect().height / mm;
  }

  function fit(block) {
    const fits = (zoom) => heightAt(block, zoom) <= PAGE_H_MM;
    let zoom = 1;
    if (!fits(1)) {
      // Binary search for the largest zoom that fits (a wider, smaller block is
      // never taller on paper, so the test is monotonic).
      let lo = 0.2;
      let hi = 1;
      for (let i = 0; i < 12; i++) {
        const mid = (lo + hi) / 2;
        if (fits(mid)) lo = mid;
        else hi = mid;
      }
      zoom = lo;
    }
    heightAt(block, zoom);
    block.dataset.zoom = zoom.toFixed(3);
  }

  function fitAll() {
    document.querySelectorAll(".fit-page").forEach(fit);
  }

  window.addEventListener("load", () => {
    // Fonts change line breaks: measure once they are in.
    (document.fonts ? document.fonts.ready : Promise.resolve()).then(() => {
      fitAll();
      if (!document.documentElement.dataset.noPrint) window.print();
    });
  });
})();
