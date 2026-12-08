import { useEffect, useRef, useState } from 'react'
import rendererSrc from 'pdfjs-dist/build/pdf.renderer.min.mjs?url'
import workerSrc from 'pdfjs-dist/build/pdf.worker.min.mjs?url'

export default function PdfPreview({ file }) {
  const containerRef = useRef(null)
  const [rendering, setRendering] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let cancelled = false
    let loadingTask
    const renderTasks = []

    async function renderPdf() {
      try {
        const pdfjsLib = await import('pdfjs-dist')
        if (cancelled) return
        pdfjsLib.GlobalWorkerOptions.rendererSrc = rendererSrc
        pdfjsLib.GlobalWorkerOptions.workerSrc = workerSrc
        loadingTask = pdfjsLib.getDocument({ data: await file.arrayBuffer() })
        const pdf = await loadingTask.promise
        const container = containerRef.current
        if (cancelled || !container) return

        for (let pageNumber = 1; pageNumber <= pdf.numPages; pageNumber += 1) {
          const page = await pdf.getPage(pageNumber)
          if (cancelled) return

          const canvas = document.createElement('canvas')
          const viewport = page.getViewport({ scale: 1.5 })
          canvas.width = viewport.width
          canvas.height = viewport.height
          canvas.setAttribute('aria-label', `Page ${pageNumber}`)
          container.appendChild(canvas)

          const task = page.render({ canvas, viewport })
          renderTasks.push(task)
          await task.promise
        }
        if (!cancelled) setRendering(false)
      } catch (renderError) {
        if (!cancelled) {
          setError(renderError)
          setRendering(false)
        }
      }
    }

    renderPdf()
    return () => {
      cancelled = true
      renderTasks.forEach((task) => task.cancel())
      if (loadingTask) loadingTask.destroy()
      containerRef.current?.replaceChildren()
    }
  }, [file])

  return (
    <section aria-label="PDF preview">
      {rendering && <p role="status" className="p-4 text-sm text-muted">Rendering PDF preview…</p>}
      {error ? (
        <p role="alert" className="p-4 text-sm text-rose">This PDF could not be displayed in the preview.</p>
      ) : (
        <div ref={containerRef} onContextMenu={(event) => event.preventDefault()} className="max-h-[75vh] overflow-y-auto bg-neutral-800 p-4 [&_canvas]:mx-auto [&_canvas]:mb-4 [&_canvas]:block [&_canvas]:h-auto [&_canvas]:max-w-full [&_canvas]:bg-white" />
      )}
    </section>
  )
}
