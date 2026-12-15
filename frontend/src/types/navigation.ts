
export type IconName =
  | 'grid'
  | 'compass'
  | 'bookmark'
  | 'sparkles'
  | 'bell'
  | 'settings'
  | 'newspaper'
  | 'users'
  | 'help'
  | 'search'
  | 'sun'
  | 'moon'
  | 'menu'
  | 'close'
  | 'arrow-up-right'
  | 'clock'
  | 'trending'
  | 'chevron'
  | 'plus'

export interface NavigationItem {
  label: string
  icon: IconName
}
