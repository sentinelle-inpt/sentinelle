import { useEffect, useRef } from 'react'

// Project the cross-sections of a twisted loop, painting the far side first.
export default function Signal() {
  const canvas = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const el = canvas.current!
    const ctx = el.getContext('2d')!
    const motion = matchMedia('(prefers-reduced-motion: reduce)')
    let frame = 0,
      visible = true,
      phase = 0,
      last = 0,
      x = 0,
      y = 0,
      dx = 0,
      dy = 0
    const { sin, cos, PI } = Math
    function paint(now: number) {
      if (!visible) return
      const still = motion.matches
      if (!still) frame = requestAnimationFrame(paint)
      if (!still && now - last < 32) return
      phase += still ? 0 : Math.min(60, now - last) * 0.00023
      last = now
      x += (dx - x) * 0.075
      y += (dy - y) * 0.075
      const a = phase + x,
        b = 0.53 + 0.28 * sin(phase * 1.7) + y
      function point(t: number) {
        const radius = 215 + 38 * cos(3 * t + phase)
        const u = radius * cos(t + a),
          v = radius * sin(t + a),
          w = 95 * sin(3 * t + phase)
        return [u, v * cos(b) - w * sin(b), w * cos(b) + v * sin(b)]
      }
      ctx.setTransform(
        el.width / 800,
        0,
        0,
        el.height / 800,
        el.width / 2,
        el.height / 2,
      )
      ctx.clearRect(-400, -400, 800, 800)
      ctx.rotate(-0.38)
      const slices = Array.from({ length: 185 }, (_, i) => {
        const t = (i * 2 * PI) / 185
        const [u, v, w] = point(t),
          [u1, v1, w1] = point(t + 0.001)
        const tilt = (w1 - w) / Math.hypot(u1 - u, v1 - v, w1 - w)
        return { u, v, w, t, tilt, angle: Math.atan2(v1 - v, u1 - u) }
      }).sort((a, b) => a.w - b.w)
      for (const { u, v, w, t, tilt, angle } of slices) {
        ctx.save()
        ctx.translate(u, v)
        ctx.rotate(angle)
        const r = 91 + 23 * sin(2 * t - phase) + 9 * cos(5 * t)
        const width = Math.max(4, r * Math.abs(tilt))
        const light = ctx.createLinearGradient(-width * 0.5, -r, width * 0.5, r)
        const shift = 0.09 * sin(4 * t + phase)
        for (const [i, color] of [
          '#fff2e3',
          '#ffad7d',
          '#ed4817',
          '#932508',
          '#391309',
          '#f64c20',
          '#ffd9b1',
          '#ff602f',
          '#a02609',
          '#3f140a',
          '#f26f41',
        ].entries()) {
          light.addColorStop(
            [
              0,
              0.04,
              0.13,
              0.26,
              0.39 + shift,
              0.52 + shift,
              0.56 + shift,
              0.6 + shift,
              0.71,
              0.91,
              1,
            ][i],
            color,
          )
        }
        ctx.beginPath()
        ctx.ellipse(0, 0, width, r, 0, 0, 2 * PI)
        ctx.fillStyle = light
        ctx.fill()
        ctx.strokeStyle = '#531b0c'
        ctx.lineWidth = 2.5
        ctx.stroke()
        ctx.fillStyle = 'rgba(48,14,5,' + Math.max(0, (210 - w) / 575) + ')'
        ctx.fill()
        ctx.restore()
      }
    }
    function aim(e: PointerEvent) {
      dx = (e.clientX / innerWidth - 0.5) * 1.3
      dy = (e.clientY / innerHeight - 0.5) * 0.9
    }
    function restart() {
      cancelAnimationFrame(frame)
      paint(performance.now() + 40)
    }
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting
      restart()
    })
    observer.observe(el)
    window.addEventListener('pointermove', aim)
    motion.addEventListener('change', restart)
    return () => {
      observer.disconnect()
      cancelAnimationFrame(frame)
      window.removeEventListener('pointermove', aim)
      motion.removeEventListener('change', restart)
    }
  }, [])
  return (
    <canvas
      className="signal"
      aria-hidden="true"
      ref={canvas}
      width={1400}
      height={1400}
    />
  )
}
