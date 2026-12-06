import { render, screen } from '@testing-library/react'

import App from './App'

describe('App', () => {
  it('shows the product name and a disabled chat button until M4', () => {
    render(<App />)

    expect(screen.getByRole('heading', { name: 'ShopAssist' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Start chat' })).toBeDisabled()
  })
})
