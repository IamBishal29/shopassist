import { render, screen } from '@testing-library/react'

import App from './App'

describe('App', () => {
  it('opens on the chat page', () => {
    render(<App />)

    expect(screen.getByRole('heading', { name: 'ShopAssist' })).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Message' })).toBeInTheDocument()
  })
})

describe('App routing', () => {
  afterEach(() => window.history.pushState({}, '', '/'))

  it('opens the admin page on /admin', () => {
    window.history.pushState({}, '', '/admin')
    render(<App />)

    expect(screen.getByRole('heading', { name: 'ShopAssist admin' })).toBeInTheDocument()
  })
})
