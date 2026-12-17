import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { fakeClient, fixture } from './fixtures.js'

vi.mock('../src/api/mock.js', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    loadSamplePoses: async (name) => ({ reference: fixture('reference.pose.json'), rehearsal: fixture(`${name}.pose.json`) }),
  }
})

const { default: App } = await import('../src/App.jsx')

describe('TaalMel app (sample flow with a fake client)', () => {
  it('runs a sample, shows scores and tips, adapts a section, and practises again', async () => {
    const user = userEvent.setup()
    const client = fakeClient()
    render(<App client={client} />)

    // Upload screen: the analyse button stays disabled without videos + consent.
    expect(screen.getByRole('button', { name: 'Analyse my rehearsal' })).toBeDisabled()
    await user.selectOptions(screen.getByRole('combobox', { name: /No videos yet/ }), 'rehearsal_wrong_arm')
    await user.click(screen.getByRole('button', { name: 'Try sample' }))

    // Results
    expect(await screen.findByText('Posture')).toBeInTheDocument()
    expect(screen.getByRole('note')).toHaveTextContent(/Sample data/)
    const timeline = screen.getByRole('group', { name: 'Counts' })
    expect(within(timeline).getAllByRole('button')).toHaveLength(32)
    expect(within(timeline).getByRole('button', { name: /Count 10: Posture tip/ })).toBeInTheDocument()
    expect(await screen.findByText(/Count 10: lift your left arm a little higher/i)).toBeInTheDocument()

    // Switch to Hindi: coaching is fetched again in Hindi.
    await user.selectOptions(screen.getByRole('combobox', { name: 'Language' }), 'hi')
    expect(await screen.findByText(/गिनती 10/)).toBeInTheDocument()
    expect(client.calls).toContainEqual(['coaching', 'hi'])
    await user.selectOptions(screen.getByRole('combobox', { name: 'भाषा' }), 'en')

    // Flag counts 17-20 and ask for a simpler move.
    await user.click(screen.getByRole('button', { name: 'Flag a hard section' }))
    await user.click(within(timeline).getByRole('button', { name: /Count 17:/ }))
    await user.click(screen.getByRole('button', { name: /Find a simpler move \(17-20\)/ }))
    expect(await screen.findByRole('heading', { name: 'A simpler move for counts 17-20' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Side step with clap' })).toBeInTheDocument()
    expect(client.calls).toContainEqual(['adapt', 17, 20, 'en'])

    // Accept, then practise again with the sample clip.
    await user.click(screen.getByRole('button', { name: 'Use the simpler move' }))
    await user.click(await screen.findByRole('button', { name: 'Practise again' }))
    await user.click(screen.getByRole('button', { name: 'Use the sample practice clip' }))
    const table = await screen.findByRole('table')
    expect(within(table).getAllByRole('row')).toHaveLength(5)
  })

  it('shows an error and returns to upload when the analysis fails', async () => {
    const user = userEvent.setup()
    render(<App client={fakeClient({ failAnalysis: true })} />)
    await user.click(screen.getByRole('button', { name: 'Try sample' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/Could not reach the TaalMel server/)
    expect(screen.getByRole('button', { name: 'Analyse my rehearsal' })).toBeInTheDocument()
  })

  it('keeps the original when the learner prefers it', async () => {
    const user = userEvent.setup()
    render(<App client={fakeClient()} />)
    await user.click(screen.getByRole('button', { name: 'Try sample' }))
    const timeline = await screen.findByRole('group', { name: 'Counts' })
    await user.click(screen.getByRole('button', { name: 'Flag a hard section' }))
    await user.click(within(timeline).getByRole('button', { name: /Count 17:/ }))
    await user.click(screen.getByRole('button', { name: /Find a simpler move/ }))
    await user.click(await screen.findByRole('button', { name: 'Keep the original' }))
    expect(await screen.findByText('You kept the original steps.')).toBeInTheDocument()
  })
})
