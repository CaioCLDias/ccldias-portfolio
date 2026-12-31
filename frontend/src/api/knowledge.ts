import type { HttpClient } from './http'
import type { DenyTerm, DenyTermWrite, PublicationReview } from './types'

/** Publishing knowledge entries and the deny list; entry CRUD goes through `AdminApi`. */
export interface KnowledgeApi {
  reviews(): Promise<PublicationReview[]>
  review(id: number): Promise<PublicationReview>
  publish(id: number): Promise<PublicationReview>
  unpublish(id: number): Promise<PublicationReview>
  denyTerms(): Promise<DenyTerm[]>
  addDenyTerm(write: DenyTermWrite): Promise<DenyTerm>
  removeDenyTerm(id: number): Promise<void>
}

const base = '/admin'

export const createKnowledgeApi = (http: HttpClient): KnowledgeApi => ({
  reviews: () => http.request('GET', `${base}/knowledge-reviews`),
  review: (id) => http.request('GET', `${base}/knowledge/${id}/review`),
  publish: (id) => http.request('POST', `${base}/knowledge/${id}/publish`),
  unpublish: (id) => http.request('POST', `${base}/knowledge/${id}/unpublish`),
  denyTerms: () => http.request('GET', `${base}/knowledge-deny-terms`),
  addDenyTerm: (write) => http.request('POST', `${base}/knowledge-deny-terms`, { body: write }),
  removeDenyTerm: (id) => http.request('DELETE', `${base}/knowledge-deny-terms/${id}`),
})
