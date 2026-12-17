import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

afterEach(() => cleanup())

// jsdom has no canvas or animation frames; the components cope with that.
if (!window.matchMedia) {
  window.matchMedia = () => ({ matches: true, addEventListener() {}, removeEventListener() {} })
}
// Silence jsdom's "not implemented" canvas warning: drawing is skipped in tests.
HTMLCanvasElement.prototype.getContext = () => null
