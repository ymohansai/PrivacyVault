import '@testing-library/jest-dom/vitest'

// jsdom has no layout engine: stub what the carousel calls.
Element.prototype.scrollTo = Element.prototype.scrollTo || function () {}
Element.prototype.scrollIntoView = Element.prototype.scrollIntoView || function () {}
