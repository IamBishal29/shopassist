import { render, screen } from '@testing-library/react'

import App from './App'

describe('App', () => {
  it('opens on the chat page', () => {
    render(<App />)

    expect(screen.getByRole('heading', { name: 'ShopAssist' })).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Message' })).toBeInTheDocument()
  })
})
